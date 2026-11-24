import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped

from app.db import Base, now, one_of, pk, ref


class AuditEvent(Base):
    """Immutable: the application's database role gets only INSERT and SELECT here (applied with the grants)."""
    __tablename__ = "audit_event"

    id: Mapped[uuid.UUID] = pk()
    occurred_at: Mapped[datetime] = now()
    actor_type: Mapped[str]
    actor_user_id: Mapped[uuid.UUID | None] = ref("app_user.id")
    actor_device_id: Mapped[uuid.UUID | None] = ref("device.id")
    organization_id: Mapped[uuid.UUID | None] = ref("organization.id")
    project_id: Mapped[uuid.UUID | None] = ref("project.id")
    action: Mapped[str]  # e.g. project.status_changed
    entity_type: Mapped[str]
    entity_id: Mapped[uuid.UUID]
    before: Mapped[dict | None]
    after: Mapped[dict | None]

    __table_args__ = (
        one_of("actor_type", ("USER", "DEVICE", "SYSTEM"), "actor_type"),
        CheckConstraint(
            "(actor_type = 'USER' AND actor_user_id IS NOT NULL AND actor_device_id IS NULL)"
            " OR (actor_type = 'DEVICE' AND actor_device_id IS NOT NULL AND actor_user_id IS NULL)"
            " OR (actor_type = 'SYSTEM' AND actor_user_id IS NULL AND actor_device_id IS NULL)",
            name="actor_matches_type"),
    )
