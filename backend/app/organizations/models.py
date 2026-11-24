import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk, ref


class Organization(Base):
    __tablename__ = "organization"

    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="ACTIVE")
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (one_of("status", ("ACTIVE", "INACTIVE"), "status"),)


class OrganizationMembership(Base):
    """User <-> Organization link with history; ending it closes the row."""
    __tablename__ = "organization_membership"

    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = ref("organization.id")
    user_id: Mapped[uuid.UUID] = ref("app_user.id")
    started_at: Mapped[datetime] = now()
    started_by: Mapped[uuid.UUID] = ref("app_user.id")
    ended_at: Mapped[datetime | None]
    ended_by: Mapped[uuid.UUID | None] = ref("app_user.id")

    __table_args__ = (
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ended_after_started"),
        Index("uq_organization_membership_current", "organization_id", "user_id",
              unique=True, postgresql_where=text("ended_at IS NULL")),
    )
