import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk, ref


class Project(Base):
    __tablename__ = "project"

    id: Mapped[uuid.UUID] = pk()
    organization_id: Mapped[uuid.UUID] = ref("organization.id")
    name: Mapped[str]
    timezone: Mapped[str]  # IANA name, validated by the backend (RN-PRJ-02)
    status: Mapped[str] = mapped_column(server_default="ACTIVE")
    created_at: Mapped[datetime] = now()
    created_by: Mapped[uuid.UUID] = ref("app_user.id")
    status_changed_at: Mapped[datetime] = now()

    __table_args__ = (
        UniqueConstraint("organization_id", "id"),  # target of the tenancy FKs (P8)
        one_of("status", ("ACTIVE", "ARCHIVED", "COMPLETED", "CANCELLED"), "status"),
    )


class ProjectMember(Base):
    """One effective role per user and project; a role change closes the row and opens another."""
    __tablename__ = "project_member"

    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = ref("project.id")
    user_id: Mapped[uuid.UUID] = ref("app_user.id")
    role: Mapped[str]
    started_at: Mapped[datetime] = now()
    started_by: Mapped[uuid.UUID] = ref("app_user.id")
    ended_at: Mapped[datetime | None]
    ended_by: Mapped[uuid.UUID | None] = ref("app_user.id")

    __table_args__ = (
        one_of("role", ("RESPONSAVEL", "VISUALIZADOR"), "role"),
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ended_after_started"),
        Index("uq_project_member_current", "project_id", "user_id",
              unique=True, postgresql_where=text("ended_at IS NULL")),
    )
