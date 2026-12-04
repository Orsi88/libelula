import io
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from PIL import Image

from app.auth import security
from app.images.inspect import inspect
from app.occurrences.service import status_after_review


@pytest.fixture(autouse=True)
def _secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret-test-secret-test-secret-1234")


def test_password_hash_roundtrip():
    h = security.hash_password("s3nha")
    assert security.verify_password(h, "s3nha") and not security.verify_password(h, "outra")
    assert not security.verify_password("not-a-hash", "s3nha")


def test_access_token_expires_after_30_minutes():
    import uuid
    uid = uuid.uuid4()
    assert security.read_access_token(security.create_access_token(uid)) == uid
    old = datetime.now(UTC) - timedelta(minutes=31)
    assert security.read_access_token(security.create_access_token(uid, old)) is None
    assert security.read_access_token("garbage") is None


def test_fifth_failure_locks_for_15_minutes():
    now, count = datetime.now(UTC), 0
    for _ in range(4):
        count, locked = security.after_failure(count, now)
        assert locked is None
    count, locked = security.after_failure(count, now)
    assert (count, locked) == (0, now + timedelta(minutes=15))
    assert security.is_locked(locked, now) and not security.is_locked(locked, locked)


def _jpeg(exif=None, gps=None) -> bytes:
    img, buf = Image.new("RGB", (8, 8)), io.BytesIO()
    e = img.getexif()
    for k, v in (exif or {}).items():
        e.get_ifd(0x8769)[k] = v
    for k, v in (gps or {}).items():
        e.get_ifd(0x8825)[k] = v
    img.save(buf, "JPEG", exif=e)
    return buf.getvalue()


def test_capture_time_uses_project_zone_when_camera_wrote_no_offset():
    info = inspect(_jpeg({0x9003: "2026:11:24 10:00:00"}), "America/Sao_Paulo")
    assert info.mime_type == "image/jpeg"
    assert info.captured_at == datetime(2026, 11, 24, 13, 0, tzinfo=UTC)


def test_capture_time_prefers_the_offset_in_the_file():
    info = inspect(_jpeg({0x9003: "2026:11:24 10:00:00", 0x9011: "+01:00"}), "America/Sao_Paulo")
    assert info.captured_at == datetime(2026, 11, 24, 9, 0, tzinfo=UTC)


def test_no_exif_means_not_tracked():
    info = inspect(_jpeg(), "America/Sao_Paulo")
    assert info.captured_at is None and info.latitude is None


def test_gps_south_west_is_negative():
    gps = {1: "S", 2: (16.0, 40.0, 48.0), 3: "W", 4: (49.0, 15.0, 18.0)}
    info = inspect(_jpeg(gps=gps), "America/Sao_Paulo")
    assert (info.latitude, info.longitude) == (Decimal("-16.680000"), Decimal("-49.255000"))


def test_rejects_files_that_are_not_jpeg_or_png():
    with pytest.raises(ValueError):
        inspect(b"%PDF-1.7 not an image", "UTC")
    buf = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buf, "GIF")
    with pytest.raises(ValueError):
        inspect(buf.getvalue(), "UTC")


def test_first_review_sets_decision_and_correction_needs_justification():
    assert status_after_review(1, "CONFIRMED", None) == "CONFIRMED"
    assert status_after_review(2, "DISCARDED", "era sombra") == "REVIEWED_DISCARDED"
    with pytest.raises(ValueError):
        status_after_review(2, "CONFIRMED", "   ")
