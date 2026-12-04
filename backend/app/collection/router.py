"""Collection schedule of a project, versioned (RN-COL-05, RNF-TRC-04). Members read; Responsável and Admin publish (P29)."""
import uuid
from datetime import UTC, datetime, time

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.audit.service import record_user_action
from app.auth.deps import DB, CurrentUser
from app.collection.models import CollectionConfigVersion
from app.devices.rules import check_collection
from app.projects.access import can_manage, project_for
from app.projects.models import Project
from app.users.models import AppUser

router = APIRouter(tags=["collection"])


class VersionOut(BaseModel):
    id: str
    days_of_week: list[int]
    window_start: time
    window_end: time
    interval_seconds: int
    valid_from: datetime
    valid_to: datetime | None
    created_by: str


class CollectionOut(BaseModel):
    timezone: str
    can_edit: bool
    current: VersionOut | None
    versions: list[VersionOut]  # newest first, the current one included


class VersionIn(BaseModel):
    days_of_week: list[int]
    window_start: time
    window_end: time
    interval_seconds: int


@router.get("/projects/{project_id}/collection")
def get_collection(project_id: uuid.UUID, s: DB, user: CurrentUser) -> CollectionOut:
    project, role = project_for(s, project_id, user)
    rows = s.execute(select(CollectionConfigVersion, AppUser.name)
                     .join(AppUser, AppUser.id == CollectionConfigVersion.created_by)
                     .where(CollectionConfigVersion.project_id == project_id)
                     .order_by(CollectionConfigVersion.valid_from.desc()))
    versions = [VersionOut(id=str(v.id), days_of_week=v.days_of_week, window_start=v.window_start,
                           window_end=v.window_end, interval_seconds=v.interval_seconds, valid_from=v.valid_from,
                           valid_to=v.valid_to, created_by=name) for v, name in rows]
    return CollectionOut(timezone=project.timezone,
                         can_edit=can_manage(role, user.is_admin) and project.status == "ACTIVE",
                         current=next((v for v in versions if v.valid_to is None), None), versions=versions)


@router.post("/projects/{project_id}/collection", status_code=status.HTTP_201_CREATED)
def publish_version(project_id: uuid.UUID, body: VersionIn, s: DB, user: CurrentUser) -> CollectionOut:
    """Closes the version in force and opens a new one; nothing already captured changes (D-08)."""
    _, role = project_for(s, project_id, user)
    project = s.scalar(select(Project).where(Project.id == project_id).with_for_update())  # one publication at a time
    if not can_manage(role, user.is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o Responsável do projeto ou um Admin altera a coleta.")
    if project.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Só projetos ativos têm a coleta alterada.")
    try:
        days = check_collection(body.days_of_week, body.window_start, body.window_end, body.interval_seconds)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    now = datetime.now(UTC)
    current = s.scalar(select(CollectionConfigVersion).where(CollectionConfigVersion.project_id == project_id,
                                                             CollectionConfigVersion.valid_to.is_(None)))
    if current:
        current.valid_to = now
        s.flush()  # the partial unique index allows one version in force
    new = CollectionConfigVersion(id=uuid.uuid4(), project_id=project_id, days_of_week=days,
                                  window_start=body.window_start, window_end=body.window_end,
                                  interval_seconds=body.interval_seconds, valid_from=now, created_by=user.id)
    s.add(new)
    record_user_action(s, user_id=user.id, action="collection.version_published", entity_type="collection_config_version",
                       entity_id=new.id, organization_id=project.organization_id, project_id=project_id,
                       before={"version_id": str(current.id)} if current else None,
                       after={"days_of_week": days, "window": f"{body.window_start}-{body.window_end}",
                              "interval_seconds": body.interval_seconds})
    s.commit()
    return get_collection(project_id, s, user)
