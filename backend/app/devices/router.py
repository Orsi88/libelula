"""Device inventory (Admin only, P26) and allocation to projects (Admin and the projects' Responsável, P27)."""
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.audit.service import record_user_action
from app.auth.deps import DB, AdminUser, CurrentUser
from app.devices.models import Device, DeviceAllocation
from app.devices.rules import allocation_refusal, new_credential, next_code
from app.organizations.models import Organization
from app.projects.access import can_manage, project_for
from app.projects.models import Project
from app.schemas import Name
from app.users.models import AppUser

router = APIRouter(tags=["devices"])


class AllocationOut(BaseModel):
    id: str
    project_id: str
    project_name: str
    allocated_at: datetime
    allocated_by: str
    deallocated_at: datetime | None = None
    deallocated_by: str | None = None
    end_reason: str | None = None


class DeviceOut(BaseModel):
    id: str
    organization_id: str
    organization_name: str
    code: str
    name: str | None
    type: str
    registration_status: str
    operational_status: str
    last_seen_at: datetime | None
    credential_active: bool
    credential_issued_at: datetime | None
    created_at: datetime
    allocation: AllocationOut | None


class DeviceDetail(DeviceOut):
    history: list[AllocationOut]


class DeviceCreated(BaseModel):
    device: DeviceOut
    credential: str  # shown once (D-04)


class DeviceIn(BaseModel):
    organization_id: uuid.UUID
    name: Name | None = None
    type: Literal["HELMET_CAMERA", "MOBILE_TEST"]


class DevicePatch(BaseModel):
    name: Name | None = None
    operational_status: Literal["OPERATIONAL", "MAINTENANCE"] | None = None  # UNAVAILABLE needs evidence (P2)
    registration_status: Literal["INACTIVE"] | None = None  # reactivation is not decided yet


class AllocateIn(BaseModel):
    device_id: uuid.UUID


class TransferIn(BaseModel):
    project_id: uuid.UUID


def _allocations(s, where) -> list[AllocationOut]:
    by, end_by = aliased(AppUser), aliased(AppUser)
    rows = s.execute(select(DeviceAllocation, Project.name, by.name, end_by.name)
                     .join(Project, Project.id == DeviceAllocation.project_id)
                     .join(by, by.id == DeviceAllocation.allocated_by)
                     .outerjoin(end_by, end_by.id == DeviceAllocation.deallocated_by)
                     .where(where).order_by(DeviceAllocation.allocated_at.desc()))
    return [AllocationOut(id=str(a.id), project_id=str(a.project_id), project_name=pname, allocated_at=a.allocated_at,
                          allocated_by=who, deallocated_at=a.deallocated_at,
                          deallocated_by=ended or ("Sistema" if a.deallocated_at else None), end_reason=a.end_reason)
            for a, pname, who, ended in rows]


def _out(s, d: Device) -> DeviceOut:
    current = _allocations(s, (DeviceAllocation.device_id == d.id) & DeviceAllocation.deallocated_at.is_(None))
    return DeviceOut(id=str(d.id), organization_id=str(d.organization_id),
                     organization_name=s.get(Organization, d.organization_id).name, code=d.code, name=d.name,
                     type=d.type, registration_status=d.registration_status, operational_status=d.operational_status,
                     last_seen_at=d.last_seen_at, credential_active=bool(d.credential_hash) and d.credential_revoked_at is None,
                     credential_issued_at=d.credential_issued_at, created_at=d.created_at,
                     allocation=current[0] if current else None)


def _device(s, device_id: uuid.UUID) -> Device:
    """Locks the device: allocation, transfer and inactivation of one device run one at a time."""
    d = s.scalar(select(Device).where(Device.id == device_id).with_for_update())
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dispositivo não encontrado.")
    return d


def _active_allocation(s, device_id: uuid.UUID) -> DeviceAllocation | None:
    return s.scalar(select(DeviceAllocation).where(DeviceAllocation.device_id == device_id,
                                                   DeviceAllocation.deallocated_at.is_(None)))


def _require_manager(s, project_id: uuid.UUID, user: AppUser, what: str) -> Project:
    project, role = project_for(s, project_id, user)
    if not can_manage(role, user.is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Só o Responsável {what} ou um Admin faz esta alteração.")
    return project


def _audit(s, user, action, d: Device, project_id=None, before=None, after=None):
    record_user_action(s, user_id=user.id, action=action, entity_type="device", entity_id=d.id,
                       organization_id=d.organization_id, project_id=project_id, before=before, after=after)


def _close(a: DeviceAllocation, user_id, reason: str) -> None:
    a.deallocated_at, a.deallocated_by, a.end_reason = datetime.now(UTC), user_id, reason


# ---------- Inventory: Admin only (P26) ----------

@router.get("/devices")
def list_devices(s: DB, _: AdminUser) -> list[DeviceOut]:
    return [_out(s, d) for d in s.scalars(select(Device).order_by(Device.organization_id, Device.code))]


@router.post("/devices", status_code=status.HTTP_201_CREATED)
def create_device(body: DeviceIn, s: DB, admin: AdminUser) -> DeviceCreated:
    org = s.scalar(select(Organization).where(Organization.id == body.organization_id).with_for_update())  # code lock
    if org is None or org.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Escolha uma organização ativa.")
    last = s.scalar(select(Device.code).where(Device.organization_id == org.id).order_by(Device.code.desc()).limit(1))
    secret, hashed = new_credential()
    d = Device(id=uuid.uuid4(), organization_id=org.id, code=next_code(last), name=body.name, type=body.type,
               credential_hash=hashed, credential_issued_at=datetime.now(UTC))
    s.add(d)
    _audit(s, admin, "device.created", d, after={"code": d.code, "type": d.type, "name": d.name})
    s.commit()
    return DeviceCreated(device=_out(s, d), credential=secret)


@router.get("/devices/{device_id}")
def get_device(device_id: uuid.UUID, s: DB, _: AdminUser) -> DeviceDetail:
    d = s.get(Device, device_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dispositivo não encontrado.")
    return DeviceDetail(**_out(s, d).model_dump(), history=_allocations(s, DeviceAllocation.device_id == d.id))


@router.patch("/devices/{device_id}")
def update_device(device_id: uuid.UUID, body: DevicePatch, s: DB, admin: AdminUser) -> DeviceDetail:
    d = _device(s, device_id)
    if d.registration_status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Dispositivo inativo não pode ser alterado.")
    before = {"name": d.name, "operational_status": d.operational_status, "registration_status": d.registration_status}
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes:
        d.name = body.name
    if body.operational_status:
        d.operational_status = body.operational_status
    if body.registration_status == "INACTIVE":  # RN-DEV-15: closes the allocation and revokes the credential
        d.registration_status, d.credential_revoked_at = "INACTIVE", datetime.now(UTC)
        if a := _active_allocation(s, d.id):
            _close(a, admin.id, "DEVICE_INACTIVATED")
    _audit(s, admin, "device.updated", d, before=before,
           after={"name": d.name, "operational_status": d.operational_status, "registration_status": d.registration_status})
    s.commit()
    return get_device(device_id, s, admin)


@router.post("/devices/{device_id}/credential")
def regenerate_credential(device_id: uuid.UUID, s: DB, admin: AdminUser) -> DeviceCreated:
    """A new secret replaces the old one, which stops working at once (RN-DEV-19)."""
    d = _device(s, device_id)
    if d.registration_status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Dispositivo inativo não recebe credencial nova.")
    secret, d.credential_hash = new_credential()
    d.credential_issued_at, d.credential_revoked_at = datetime.now(UTC), None
    _audit(s, admin, "device.credential_regenerated", d)
    s.commit()
    return DeviceCreated(device=_out(s, d), credential=secret)


# ---------- Allocation: Admin and the projects' Responsável (P27) ----------

@router.get("/projects/{project_id}/devices")
def project_devices(project_id: uuid.UUID, s: DB, user: CurrentUser) -> list[DeviceOut]:
    """D-10: devices allocated to the project now; any member can see them."""
    project_for(s, project_id, user)
    ids = s.scalars(select(DeviceAllocation.device_id).where(DeviceAllocation.project_id == project_id,
                                                             DeviceAllocation.deallocated_at.is_(None)))
    return [_out(s, s.get(Device, i)) for i in ids]


@router.get("/projects/{project_id}/available-devices")
def available_devices(project_id: uuid.UUID, s: DB, user: CurrentUser) -> list[DeviceOut]:
    """D-05/D-11: active, operational and unallocated devices of the project's organization."""
    project = _require_manager(s, project_id, user, "do projeto")
    busy = select(DeviceAllocation.device_id).where(DeviceAllocation.deallocated_at.is_(None))
    rows = s.scalars(select(Device).where(Device.organization_id == project.organization_id,
                                          Device.registration_status == "ACTIVE",
                                          Device.operational_status == "OPERATIONAL",
                                          Device.id.not_in(busy)).order_by(Device.code))
    return [_out(s, d) for d in rows]


@router.post("/projects/{project_id}/devices", status_code=status.HTTP_201_CREATED)
def allocate(project_id: uuid.UUID, body: AllocateIn, s: DB, user: CurrentUser) -> DeviceOut:
    project = _require_manager(s, project_id, user, "do projeto")
    d = _device(s, body.device_id)
    if d.organization_id != project.organization_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dispositivo não encontrado.")
    refusal = allocation_refusal(d.registration_status, d.operational_status,
                                 _active_allocation(s, d.id) is not None, project.status)
    if refusal:
        raise HTTPException(status.HTTP_409_CONFLICT, refusal)
    a = DeviceAllocation(organization_id=d.organization_id, device_id=d.id, project_id=project.id,
                         follow_project_collection_config=True, allocated_by=user.id)
    s.add(a)
    _audit(s, user, "device.allocated", d, project_id=project.id, after={"project_id": str(project.id)})
    s.commit()
    return _out(s, d)


@router.post("/devices/{device_id}/transfer")
def transfer(device_id: uuid.UUID, body: TransferIn, s: DB, user: CurrentUser) -> DeviceOut:
    """Closes the current allocation and opens one in the target project (D-06). Needs rights on both ends."""
    d = _device(s, device_id)
    current = _active_allocation(s, d.id)
    if current is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este dispositivo não está alocado; use Alocar.")
    if current.project_id == body.project_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "O dispositivo já está neste projeto.")
    _require_manager(s, current.project_id, user, "do projeto de origem")
    target = _require_manager(s, body.project_id, user, "do projeto de destino")
    if target.organization_id != d.organization_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projeto não encontrado.")
    refusal = allocation_refusal(d.registration_status, d.operational_status, False, target.status)
    if refusal:
        raise HTTPException(status.HTTP_409_CONFLICT, refusal)
    _close(current, user.id, "TRANSFERRED")
    s.flush()  # the partial unique index allows one open allocation per device
    s.add(DeviceAllocation(organization_id=d.organization_id, device_id=d.id, project_id=target.id,
                           follow_project_collection_config=True, allocated_by=user.id))
    _audit(s, user, "device.transferred", d, project_id=target.id,
           before={"project_id": str(current.project_id)}, after={"project_id": str(target.id)})
    s.commit()
    return _out(s, d)


@router.post("/devices/{device_id}/release")
def release(device_id: uuid.UUID, s: DB, user: CurrentUser) -> DeviceOut:
    """The device goes back to the inventory; images already received stay with the project (D-06)."""
    d = _device(s, device_id)
    current = _active_allocation(s, d.id)
    if current is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este dispositivo não está alocado.")
    _require_manager(s, current.project_id, user, "do projeto")
    _close(current, user.id, "RELEASED")
    _audit(s, user, "device.released", d, project_id=current.project_id, before={"project_id": str(current.project_id)})
    s.commit()
    return _out(s, d)

