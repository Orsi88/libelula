import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk, ref


class Device(Base):
    """Organization inventory. Available/Allocated is derived from device_allocation, never stored."""
    __tablename__ = "device"

    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = ref("organization.id")
    code: Mapped[str]
    name: Mapped[str | None]
    type: Mapped[str]
    registration_status: Mapped[str] = mapped_column(server_default="ACTIVE")
    operational_status: Mapped[str] = mapped_column(server_default="OPERATIONAL")
    credential_hash: Mapped[str | None]
    credential_issued_at: Mapped[datetime | None]
    credential_revoked_at: Mapped[datetime | None]
    last_seen_at: Mapped[datetime | None]  # heartbeat or image; evidence for UNAVAILABLE (P2)
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("organization_id", "code"),
        UniqueConstraint("organization_id", "id"),  # target of the tenancy FKs (P8)
        one_of("type", ("HELMET_CAMERA", "MOBILE_TEST"), "type"),
        one_of("registration_status", ("ACTIVE", "INACTIVE"), "registration_status"),
        one_of("operational_status", ("OPERATIONAL", "MAINTENANCE", "UNAVAILABLE"), "operational_status"),
    )


class DeviceAllocation(Base):
    __tablename__ = "device_allocation"

    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = ref("organization.id")
    device_id: Mapped[uuid.UUID]
    project_id: Mapped[uuid.UUID]
    follow_project_collection_config: Mapped[bool]
    allocated_at: Mapped[datetime] = now()
    allocated_by: Mapped[uuid.UUID] = ref("app_user.id")
    deallocated_at: Mapped[datetime | None]
    deallocated_by: Mapped[uuid.UUID | None] = ref("app_user.id")  # null when the system closes it
    end_reason: Mapped[str | None]

    __table_args__ = (
        # Device and project must belong to the same organization (RN-DEV-06, RNF-SEC-08, P8)
        ForeignKeyConstraint(["organization_id", "device_id"], ["device.organization_id", "device.id"],
                             ondelete="RESTRICT"),
        ForeignKeyConstraint(["organization_id", "project_id"], ["project.organization_id", "project.id"],
                             ondelete="RESTRICT"),
        UniqueConstraint("id", "device_id", "project_id"),  # target of image's allocation FK
        one_of("end_reason", ("RELEASED", "TRANSFERRED", "DEVICE_INACTIVATED", "PROJECT_CLOSED"), "end_reason"),
        CheckConstraint("(deallocated_at IS NULL) = (end_reason IS NULL)", name="end_reason_when_closed"),
        CheckConstraint("deallocated_at IS NULL OR deallocated_at >= allocated_at", name="ended_after_started"),
        Index("uq_device_allocation_active", "device_id",
              unique=True, postgresql_where=text("deallocated_at IS NULL")),  # RN-DEV-05
    )
