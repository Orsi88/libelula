import io

from PIL import Image

from app.images.inspect import DISPLAY_MAX, display_copy
from app.ml_models.service import reprocess_refusal


def test_reprocess_allowed_only_when_everything_is_in_place():
    assert reprocess_refusal("ACTIVE", "TEMPORARY", True, False) is None
    assert reprocess_refusal("ACTIVE", "PERMANENT", True, False) is None


def test_reprocess_refusals():
    for status in ("ARCHIVED", "COMPLETED", "CANCELLED"):  # P25, P22
        assert "Projeto" in reprocess_refusal(status, "TEMPORARY", True, False)
    assert "removido" in reprocess_refusal("ACTIVE", "DELETED", True, False)  # P20
    assert "modelo ativa" in reprocess_refusal("ACTIVE", "TEMPORARY", False, False)
    assert "na fila" in reprocess_refusal("ACTIVE", "TEMPORARY", True, True)


def _png_with_exif(w, h, orientation=1):
    exif = Image.Exif()
    exif[0x010F], exif[0x0112] = "Samsung", orientation
    out = io.BytesIO()
    Image.new("RGB", (w, h), "gray").save(out, "PNG", exif=exif)
    return out.getvalue()


def test_display_copy_is_reduced_jpeg_without_exif():
    copy = Image.open(io.BytesIO(display_copy(_png_with_exif(4000, 3000))))
    assert copy.format == "JPEG" and max(copy.size) == DISPLAY_MAX
    assert not copy.getexif()


def test_display_copy_applies_orientation_and_keeps_small_images():
    copy = Image.open(io.BytesIO(display_copy(_png_with_exif(400, 300, orientation=6))))  # rotated 90°
    assert copy.size == (300, 400)
