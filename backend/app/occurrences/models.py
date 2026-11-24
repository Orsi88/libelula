import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk, ref


class Occurrence(Base):
    """Possible anomaly awaiting or after human review; one per image (P1)."""
    __tablename__ = "occurrence"

    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = ref("project.id")
    image_id: Mapped[uuid.UUID]
    origin_analysis_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(server_default="AWAITING_REVIEW")
    created_at: Mapped[datetime] = now()

    __table_args__ = (
        # The image belongs to the project, and the origin analysis belongs to the image
        ForeignKeyConstraint(["image_id", "project_id"], ["image.id", "image.project_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["origin_analysis_id", "image_id"], ["analysis.id", "analysis.image_id"],
                             ondelete="RESTRICT"),
        UniqueConstraint("image_id"),
        UniqueConstraint("origin_analysis_id"),
        one_of("status", ("AWAITING_REVIEW", "CONFIRMED", "DISCARDED", "REVIEWED_CONFIRMED", "REVIEWED_DISCARDED"),
               "status"),
    )


class OccurrenceReview(Base):
    """Append-only human decisions; sequence 1 = first review, 2+ = correction."""
    __tablename__ = "occurrence_review"

    id: Mapped[uuid.UUID] = pk()
    occurrence_id: Mapped[uuid.UUID] = ref("occurrence.id")
    sequence: Mapped[int]
    decision: Mapped[str]
    justification: Mapped[str | None]
    reviewed_by: Mapped[uuid.UUID] = ref("app_user.id")
    reviewed_at: Mapped[datetime] = now()

    __table_args__ = (
        UniqueConstraint("occurrence_id", "sequence"),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        one_of("decision", ("CONFIRMED", "DISCARDED"), "decision"),
        CheckConstraint("sequence = 1 OR length(trim(justification)) > 0", name="justification_on_correction"),
    )
