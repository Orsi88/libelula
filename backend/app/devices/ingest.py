"""What a device calls, authenticated by its credential instead of a user login.

The PWA page /dispositivo uses it to make a phone act as the helmet camera; the real helmet will call the same API.
"""
import hashlib
import uuid
from datetime import UTC, datetime, time
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Header, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import or_, select

from app.audit.service import record_device_action
from app.auth.deps import DB
from app.collection.models import CollectionConfigVersion
from app.config import settings
from app.devices.models import Device, DeviceAllocation
from app.devices.rules import capture_refusal, credential_hash
from app.images.inspect import MAX_BYTES, inspect
from app.images.models import Image
from app.ml_models.service import active_version, enqueue_after_commit, queue_analysis
from app.projects.models import Project
from app.storage import put_bytes

router = APIRouter(prefix="/device", tags=["device"])


def current_device(s: DB, x_device_credential: Annotated[str | None, Header()] = None) -> Device:
    """The active device whose credential matches; every contact counts as a sign of life (P2)."""
    # ponytail: lookup by hash without an index; add one when the inventory grows past a few hundred devices
    d = s.scalar(select(Device).where(Device.credential_hash == credential_hash(x_device_credential or ""),
                                      Device.credential_revoked_at.is_(None), Device.registration_status == "ACTIVE"))
    if d is None or not x_device_credential:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credencial de dispositivo inválida ou revogada.")
    d.last_seen_at = datetime.now(UTC)
    return d


CurrentDevice = Annotated[Device, Depends(current_device)]


class Window(BaseModel):
    days_of_week: list[int]
    window_start: time
    window_end: time
    interval_seconds: int


class DeviceMe(BaseModel):
    code: str
    name: str | None
    type: str
    project_id: str | None
    project_name: str | None
    project_status: str | None
    timezone: str | None
    allocated_at: datetime | None
    collection: Window | None
    server_time: datetime


class CaptureResult(BaseModel):
    status: str  # accepted | duplicate
    image_id: str
    analysis_queued: bool


def _allocation(s, d: Device) -> tuple[DeviceAllocation, Project] | tuple[None, None]:
    row = s.execute(select(DeviceAllocation, Project).join(Project, Project.id == DeviceAllocation.project_id)
                    .where(DeviceAllocation.device_id == d.id, DeviceAllocation.deallocated_at.is_(None))).first()
    return (row[0], row[1]) if row else (None, None)


def _version_at(s, project_id: uuid.UUID, at: datetime) -> CollectionConfigVersion | None:
    """The collection version in force at `at` (RN-COL-05), not just today's."""
    return s.scalar(select(CollectionConfigVersion).where(
        CollectionConfigVersion.project_id == project_id, CollectionConfigVersion.valid_from <= at,
        or_(CollectionConfigVersion.valid_to.is_(None), CollectionConfigVersion.valid_to > at)))


@router.get("/me")
def me(s: DB, d: CurrentDevice) -> DeviceMe:
    a, p = _allocation(s, d)
    now = datetime.now(UTC)
    v = _version_at(s, p.id, now) if p else None
    s.commit()  # last_seen_at
    return DeviceMe(code=d.code, name=d.name, type=d.type, project_id=str(p.id) if p else None,
                    project_name=p.name if p else None, project_status=p.status if p else None,
                    timezone=p.timezone if p else None, allocated_at=a.allocated_at if a else None,
                    collection=Window(days_of_week=v.days_of_week, window_start=v.window_start, window_end=v.window_end,
                                      interval_seconds=v.interval_seconds) if v else None,
                    server_time=now)


@router.post("/images")
async def capture(s: DB, d: CurrentDevice, file: UploadFile, captured_at: Annotated[datetime, Form()],
                  latitude: Annotated[Decimal | None, Form(ge=-90, le=90)] = None,
                  longitude: Annotated[Decimal | None, Form(ge=-180, le=180)] = None,
                  accuracy_m: Annotated[Decimal | None, Form(ge=0)] = None) -> CaptureResult:
    """One automatic capture. The capture time comes from the device, never from the upload (RN-IMG-08)."""
    def refuse(code, reason):
        s.commit()  # keep last_seen_at: the device did talk to us
        raise HTTPException(code, reason)

    if captured_at.tzinfo is None:
        refuse(status.HTTP_422_UNPROCESSABLE_ENTITY, "captured_at precisa de fuso horário (ISO 8601)")
    a, p = _allocation(s, d)
    if a is None:
        refuse(status.HTTP_409_CONFLICT, "dispositivo sem alocação vigente")  # D-12 will keep these for review
    if p.status != "ACTIVE":
        refuse(status.HTTP_409_CONFLICT, "o projeto não recebe novas imagens")  # RN-PRJ-14/16
    at = captured_at.astimezone(UTC)
    local = at.astimezone(ZoneInfo(p.timezone))
    v = _version_at(s, p.id, at)
    reason = capture_refusal(at, datetime.now(UTC), a.allocated_at, local.isoweekday(), local.time(),
                             v.days_of_week if v else None, v.window_start if v else None, v.window_end if v else None)
    if reason:
        refuse(status.HTTP_409_CONFLICT, reason)

    data = await file.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        refuse(status.HTTP_422_UNPROCESSABLE_ENTITY, "arquivo vazio ou maior que 20 MB")
    try:
        info = inspect(data, p.timezone)
    except ValueError as exc:
        refuse(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    sha = hashlib.sha256(data).hexdigest()
    if existing := s.scalar(select(Image.id).where(Image.project_id == p.id, Image.sha256 == sha)):
        s.commit()
        return CaptureResult(status="duplicate", image_id=str(existing), analysis_queued=False)  # a retried request

    image_id = uuid.uuid4()
    image = Image(id=image_id, organization_id=p.organization_id, project_id=p.id, origin="AUTOMATIC_DEVICE",
                  device_id=d.id, allocation_id=a.id, captured_at=at,
                  latitude=latitude if latitude is not None and longitude is not None else info.latitude,
                  longitude=longitude if latitude is not None and longitude is not None else info.longitude,
                  location_accuracy_m=accuracy_m if latitude is not None and longitude is not None else None,
                  exif_metadata=info.exif, sha256=sha, mime_type=info.mime_type, size_bytes=len(data),
                  original_filename=f"{d.code}-{local:%Y%m%d-%H%M%S}.{info.extension}",  # project local time
                  storage_key=f"{p.id}/{image_id}.{info.extension}")
    s.add(image)
    s.flush()
    put_bytes(settings().s3_bucket_images, image.storage_key, data, info.mime_type)
    version = active_version(s)
    analysis = queue_analysis(s, image, version) if version else None  # none active: stays RECEIVED (P11)
    record_device_action(s, device_id=d.id, action="image.captured", entity_type="image", entity_id=image_id,
                         organization_id=p.organization_id, project_id=p.id,
                         after={"sha256": sha, "allocation_id": str(a.id), "captured_at": at.isoformat()})
    s.commit()
    if analysis:
        enqueue_after_commit([analysis.id])
    return CaptureResult(status="accepted", image_id=str(image_id), analysis_queued=analysis is not None)
