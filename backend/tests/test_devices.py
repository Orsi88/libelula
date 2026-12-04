from datetime import time

import pytest

from app.devices.rules import allocation_refusal, check_collection, credential_hash, new_credential, next_code


def test_codes_are_sequential_per_organization():
    assert next_code(None) == "DEV-000001"
    assert next_code("DEV-000041") == "DEV-000042"


def test_credential_is_random_and_kept_only_as_hash():
    a, ha = new_credential()
    b, _ = new_credential()
    assert a != b and a.startswith("cred_") and len(a) > 40
    assert ha == credential_hash(a) and a not in ha


def test_allocation_refusals():
    assert allocation_refusal("ACTIVE", "OPERATIONAL", False, "ACTIVE") is None
    assert "ativos" in allocation_refusal("ACTIVE", "OPERATIONAL", False, "ARCHIVED")
    assert "inativo" in allocation_refusal("INACTIVE", "OPERATIONAL", False, "ACTIVE")
    assert "manutenção" in allocation_refusal("ACTIVE", "MAINTENANCE", False, "ACTIVE")
    assert "transferência" in allocation_refusal("ACTIVE", "OPERATIONAL", True, "ACTIVE")


def test_collection_validation():
    assert check_collection([5, 1, 1], time(8), time(17), 30) == [1, 5]
    with pytest.raises(ValueError, match="dia"):
        check_collection([], time(8), time(17), 30)
    with pytest.raises(ValueError, match="meia-noite"):
        check_collection([1], time(22), time(6), 30)  # P4
    with pytest.raises(ValueError, match="intervalo"):
        check_collection([1], time(8), time(17), 45)


def test_capture_refusals():
    from datetime import UTC, datetime, timedelta

    from app.devices.rules import capture_refusal

    now = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)
    alloc = now - timedelta(days=1)
    week = [1, 2, 3, 4, 5]
    ok = dict(local_day=1, local_time=time(11, 0), version_days=week, start=time(8), end=time(17))
    assert capture_refusal(now, now, alloc, **ok) is None
    assert capture_refusal(now + timedelta(minutes=4), now, alloc, **ok) is None  # clock a little ahead
    assert "futuro" in capture_refusal(now + timedelta(minutes=6), now, alloc, **ok)
    assert "antes da alocação" in capture_refusal(alloc - timedelta(seconds=1), now, alloc, **ok)
    assert "coleta definida" in capture_refusal(now, now, alloc, **{**ok, "version_days": None, "start": None, "end": None})
    assert "janela" in capture_refusal(now, now, alloc, **{**ok, "local_day": 6})  # Saturday (P31)
    assert "janela" in capture_refusal(now, now, alloc, **{**ok, "local_time": time(17)})  # end is exclusive
    assert "janela" in capture_refusal(now, now, alloc, **{**ok, "local_time": time(7, 59)})
