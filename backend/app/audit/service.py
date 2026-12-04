import uuid

from sqlalchemy.orm import Session

from app.audit.models import AuditEvent


def record_user_action(s: Session, *, user_id: uuid.UUID, action: str, entity_type: str, entity_id: uuid.UUID,
                       organization_id: uuid.UUID | None = None, project_id: uuid.UUID | None = None,
                       before: dict | None = None, after: dict | None = None) -> None:
    """Adds to the caller's transaction, so the event exists only if the action is committed (P5)."""
    _record(s, "USER", user_id, None, action, entity_type, entity_id, organization_id, project_id, before, after)


def record_device_action(s: Session, *, device_id: uuid.UUID, action: str, entity_type: str, entity_id: uuid.UUID,
                         organization_id: uuid.UUID | None = None, project_id: uuid.UUID | None = None,
                         after: dict | None = None) -> None:
    """Same as record_user_action, with a device as the actor (automatic capture)."""
    _record(s, "DEVICE", None, device_id, action, entity_type, entity_id, organization_id, project_id, None, after)


def _record(s, actor_type, user_id, device_id, action, entity_type, entity_id, organization_id, project_id, before, after):
    s.flush()  # the audited rows first: without ORM relationships the flush order is not guaranteed
    s.add(AuditEvent(actor_type=actor_type, actor_user_id=user_id, actor_device_id=device_id, action=action,
                     entity_type=entity_type, entity_id=entity_id, organization_id=organization_id,
                     project_id=project_id, before=before, after=after))
