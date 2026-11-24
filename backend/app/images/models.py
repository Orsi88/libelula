import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CHAR, BigInteger, CheckConstraint, ForeignKeyConstraint, Numeric, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, one_of, pk, ref


class Image(Base):
    """Logical identity of a received image; the row outlives the temporary binary (RN-STO-03)."""
    __tablename__ = "image"

    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = ref("organization.id")
    project_id: Mapped[uuid.UUID]
    origin: Mapped[str]
    device_id: Mapped[uuid.UUID | None] = ref("device.id")
    allocation_id: Mapped[uuid.UUID | None]
    captured_by: Mapped[uuid.UUID | None] = ref("app_user.id")
    uploaded_by: Mapped[uuid.UUID | None] = ref("app_user.id")
    captured_at: Mapped[datetime | None]  # null = "Not tracked"; never the upload time (RN-IMG-08)
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())
    processed_at: Mapped[datetime | None]
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    location_accuracy_m: Mapped[Decimal | None] = mapped_column(Numeric)
    exif_metadata: Mapped[dict | None]
    sha256: Mapped[str] = mapped_column(CHAR(64))
    mime_type: Mapped[str]
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    original_filename: Mapped[str | None]
    storage_key: Mapped[str | None]
    storage_status: Mapped[str] = mapped_column(server_default="TEMPORARY")
    processing_status: Mapped[str] = mapped_column(server_default="RECEIVED")

    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "project_id"], ["project.organization_id", "project.id"],
                             ondelete="RESTRICT"),
        # The allocation must be this device's allocation to this project (RNF-TRC-02)
        ForeignKeyConstraint(["allocation_id", "device_id", "project_id"],
                             ["device_allocation.id", "device_allocation.device_id", "device_allocation.project_id"],
                             ondelete="RESTRICT"),
        UniqueConstraint("project_id", "sha256"),  # dedup per project (RN-IMG-16/17/20)
        UniqueConstraint("id", "project_id"),  # target of occurrence's FK
        one_of("origin", ("AUTOMATIC_DEVICE", "APP_CAPTURE", "UPLOAD"), "origin"),
        CheckConstraint(
            "(origin = 'AUTOMATIC_DEVICE' AND device_id IS NOT NULL AND allocation_id IS NOT NULL"
            " AND captured_by IS NULL AND uploaded_by IS NULL)"
            " OR (origin = 'APP_CAPTURE' AND device_id IS NULL AND allocation_id IS NULL"
            " AND captured_by IS NOT NULL AND uploaded_by IS NULL)"
            " OR (origin = 'UPLOAD' AND device_id IS NULL AND allocation_id IS NULL"
            " AND uploaded_by IS NOT NULL AND captured_by IS NULL)",
            name="origin_context"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="location_pair"),
        CheckConstraint("latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180", name="location_range"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_hex"),
        one_of("mime_type", ("image/jpeg", "image/png"), "mime_type"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        one_of("storage_status", ("TEMPORARY", "PERMANENT", "DELETED"), "storage_status"),
        CheckConstraint("(storage_key IS NULL) = (storage_status = 'DELETED')", name="storage_key_unless_deleted"),
        one_of("processing_status", ("RECEIVED", "QUEUED", "PROCESSING", "PROCESSED", "FAILED"), "processing_status"),
    )
