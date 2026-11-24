import uuid
from datetime import datetime, time

from sqlalchemy import CheckConstraint, Index, SmallInteger, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk, ref

INTERVALS_S = (10, 30, 60, 300, 600, 1800)  # RN-COL-02


class CollectionConfigVersion(Base):
    """Versioned schedule of a project; local times in the project's time zone (RN-COL-04)."""
    __tablename__ = "collection_config_version"

    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = ref("project.id")
    days_of_week: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))  # ISO, 1 = Monday
    window_start: Mapped[time]
    window_end: Mapped[time]
    interval_seconds: Mapped[int]
    valid_from: Mapped[datetime] = now()
    valid_to: Mapped[datetime | None]
    created_by: Mapped[uuid.UUID] = ref("app_user.id")
    created_at: Mapped[datetime] = now()

    __table_args__ = (
        CheckConstraint("cardinality(days_of_week) > 0 AND days_of_week <@ ARRAY[1,2,3,4,5,6,7]::smallint[]",
                        name="days_of_week"),
        CheckConstraint("window_start < window_end", name="window_same_day"),  # no midnight crossing (P4)
        one_of("interval_seconds", INTERVALS_S, "interval_seconds"),
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="valid_range"),
        Index("uq_collection_config_version_current", "project_id",
              unique=True, postgresql_where=text("valid_to IS NULL")),
    )
