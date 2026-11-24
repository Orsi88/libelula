import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped

from app.db import Base, now, one_of, pk, ref


class ReportEmission(Base):
    """Created only after the PDF was generated; the PDF itself is never stored (RN-REP-07/08/09)."""
    __tablename__ = "report_emission"

    id: Mapped[uuid.UUID] = pk()
    code: Mapped[str]  # REL-AAAA-NNNNNN, sequence restarts each year (P3)
    project_id: Mapped[uuid.UUID] = ref("project.id")
    scope: Mapped[str]
    period_start: Mapped[date | None]
    period_end: Mapped[date | None]
    issued_by: Mapped[uuid.UUID] = ref("app_user.id")
    issued_at: Mapped[datetime] = now()

    __table_args__ = (
        UniqueConstraint("code"),
        CheckConstraint("code ~ '^REL-[0-9]{4}-[0-9]{6}$'", name="code_format"),
        one_of("scope", ("FULL", "PERIOD"), "scope"),
        CheckConstraint(
            "(scope = 'FULL' AND period_start IS NULL AND period_end IS NULL)"
            " OR (scope = 'PERIOD' AND period_start IS NOT NULL AND period_end IS NOT NULL"
            " AND period_start <= period_end)",
            name="period_matches_scope"),
    )
