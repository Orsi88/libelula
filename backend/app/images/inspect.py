"""What the file itself says: real format, capture time and location from EXIF (RN-IMG-04/05/08/09/13/15).

Pure functions over bytes, no database and no storage.
"""
import io
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from PIL import ExifTags, Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 20 * 1024 * 1024  # RN-IMG-06
FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png")}

_EXIF_IFD, _GPS_IFD = 0x8769, 0x8825
_DATETIME_ORIGINAL, _OFFSET_TIME_ORIGINAL = 0x9003, 0x9011


@dataclass
class FileInfo:
    mime_type: str
    extension: str
    captured_at: datetime | None
    latitude: Decimal | None
    longitude: Decimal | None
    exif: dict | None


def inspect(data: bytes, project_tz: str) -> FileInfo:
    """Raises ValueError when the bytes are not a valid JPEG or PNG, whatever the file name says."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            fmt, exif = img.format, img.getexif()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("arquivo não é uma imagem válida") from exc
    if fmt not in FORMATS:
        raise ValueError("formato não aceito: envie JPEG ou PNG")

    main, sub, gps = dict(exif), exif.get_ifd(_EXIF_IFD), exif.get_ifd(_GPS_IFD)
    lat, lon = _gps(gps)
    tags = {**_named(main, ExifTags.TAGS), **_named(sub, ExifTags.TAGS), **_named(gps, ExifTags.GPSTAGS)}
    return FileInfo(*FORMATS[fmt], captured_at=_captured_at(sub, project_tz), latitude=lat, longitude=lon,
                    exif=tags or None)


def _captured_at(sub: dict, project_tz: str) -> datetime | None:
    """DateTimeOriginal, with its own offset when the camera wrote one, else read in the project's time zone.
    None means "Not tracked": the upload time is never used (RN-IMG-08)."""
    raw = sub.get(_DATETIME_ORIGINAL)
    try:
        local = datetime.strptime(str(raw).strip("\x00 "), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    offset = str(sub.get(_OFFSET_TIME_ORIGINAL, "")).strip("\x00 ")
    try:
        sign = -1 if offset.startswith("-") else 1
        hours, minutes = offset.lstrip("+-").split(":")
        tz = timezone(sign * timedelta(hours=int(hours), minutes=int(minutes)))
    except ValueError:
        tz = ZoneInfo(project_tz)
    return local.replace(tzinfo=tz).astimezone(UTC)


def _gps(gps: dict) -> tuple[Decimal | None, Decimal | None]:
    try:
        lat = _degrees(gps[2], gps[1], "S")
        lon = _degrees(gps[4], gps[3], "W")
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None, None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, None
    return Decimal(f"{lat:.6f}"), Decimal(f"{lon:.6f}")


def _degrees(dms, ref, negative: str) -> float:
    d, m, s = (float(x) for x in dms)
    value = d + m / 60 + s / 3600
    return -value if str(ref).strip("\x00 ").upper() == negative else value


def _named(tags: dict, names: dict) -> dict:
    out = {}
    for key, value in tags.items():
        if key in (_EXIF_IFD, _GPS_IFD):
            continue  # sub-IFD pointers, read separately
        safe = _json_safe(value)
        if safe is not None:
            out[names.get(key, str(key))] = safe
    return out


def _json_safe(value):
    """jsonb rejects NaN and \\u0000; binary tags (maker notes, thumbnails) are dropped."""
    if isinstance(value, bytes):
        return None
    if isinstance(value, str):
        return value.replace("\x00", "").strip() or None
    if isinstance(value, bool | int):
        return value
    if isinstance(value, tuple | list):
        items = [_json_safe(v) for v in value]
        return items if all(i is not None for i in items) else None
    try:
        number = float(value)  # IFDRational and other numbers
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return number if math.isfinite(number) else None


DISPLAY_MAX = 1280  # P24: the screen gets a reduced copy; the original never leaves the server


def display_copy(data: bytes) -> bytes:
    """JPEG of at most DISPLAY_MAX px on the longest side, upright and without EXIF (P24)."""
    with Image.open(io.BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")  # the orientation tag goes away with the EXIF
        img.thumbnail((DISPLAY_MAX, DISPLAY_MAX))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()
