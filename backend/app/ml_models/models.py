import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Numeric, UniqueConstraint, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk, ref


class Model(Base):
    __tablename__ = "model"

    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str]
    task: Mapped[str]  # e.g. CLASSIFICATION; nothing hard-coded as isCracked
    description: Mapped[str | None]
    created_at: Mapped[datetime] = now()

    __table_args__ = (UniqueConstraint("name"),)


class ModelVersion(Base):
    """Immutable once registered; only is_active/activated_at change."""
    __tablename__ = "model_version"

    id: Mapped[uuid.UUID] = pk()
    model_id: Mapped[uuid.UUID] = ref("model.id")
    version_label: Mapped[str]
    variant: Mapped[str]  # exact YOLO variant, e.g. yolo11n-cls
    labels: Mapped[list]
    positive_label: Mapped[str]
    threshold: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    weights_key: Mapped[str]  # key in libelula-models
    metrics: Mapped[dict]
    training_metadata: Mapped[dict]
    is_active: Mapped[bool] = mapped_column(server_default=false())
    activated_at: Mapped[datetime | None]
    registered_by: Mapped[uuid.UUID] = ref("app_user.id")
    registered_at: Mapped[datetime] = now()

    __table_args__ = (
        UniqueConstraint("model_id", "version_label"),
        CheckConstraint("threshold > 0 AND threshold < 1", name="threshold_range"),
        CheckConstraint("NOT is_active OR activated_at IS NOT NULL", name="activated_when_active"),
        Index("uq_model_version_single_active", "is_active",
              unique=True, postgresql_where=text("is_active")),  # one global active version (RN-AI-05)
    )


class Analysis(Base):
    """One run of a model version on an image; never overwritten (RN-AI-13)."""
    __tablename__ = "analysis"

    id: Mapped[uuid.UUID] = pk()
    image_id: Mapped[uuid.UUID] = ref("image.id")
    model_version_id: Mapped[uuid.UUID] = ref("model_version.id")
    status: Mapped[str] = mapped_column(server_default="QUEUED")
    requested_by: Mapped[uuid.UUID | None] = ref("app_user.id")  # null = automatic on ingestion
    requested_at: Mapped[datetime] = now()
    finished_at: Mapped[datetime | None]
    predicted_label: Mapped[str | None]
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    scores: Mapped[dict | None]
    is_possible_anomaly: Mapped[bool | None]
    error_message: Mapped[str | None]

    __table_args__ = (
        UniqueConstraint("id", "image_id"),  # target of occurrence's FK
        one_of("status", ("QUEUED", "RUNNING", "SUCCEEDED", "FAILED"), "status"),
        CheckConstraint(
            "status <> 'SUCCEEDED' OR (finished_at IS NOT NULL AND predicted_label IS NOT NULL"
            " AND confidence IS NOT NULL AND is_possible_anomaly IS NOT NULL)",
            name="result_when_succeeded"),
        CheckConstraint("status <> 'FAILED' OR finished_at IS NOT NULL", name="finished_when_failed"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_range"),
    )
