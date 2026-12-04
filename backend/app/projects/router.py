import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select, update

from app.audit.service import record_user_action
from app.auth.deps import DB, AdminUser, CurrentUser
from app.devices.models import DeviceAllocation
from app.occurrences.models import Occurrence
from app.organizations.models import Organization, OrganizationMembership
from app.projects.access import can_manage, can_review, can_upload, project_for
from app.projects.models import Project, ProjectMember
from app.projects.rules import FINAL, check_keeps_responsavel, check_timezone, check_transition
from app.schemas import Name
from app.users.models import AppUser

router = APIRouter(prefix="/projects", tags=["projects"])

Role = Literal["RESPONSAVEL", "VISUALIZADOR"]


class ProjectOut(BaseModel):
    id: str
    name: str
    status: str
    timezone: str
    organization_id: str
    organization_name: str
    role: str | None  # None = Admin without a role in the project
    can_upload: bool
    can_review: bool
    can_manage: bool


class ProjectIn(BaseModel):
    organization_id: uuid.UUID
    name: Name
    timezone: str = "America/Sao_Paulo"
    responsavel_id: uuid.UUID  # a project is born with its first Responsável (RN-PRJ-03)


class StatusIn(BaseModel):
    status: Literal["ACTIVE", "ARCHIVED", "COMPLETED", "CANCELLED"]


class MemberOut(BaseModel):
    user_id: str
    name: str
    email: str
    role: str
    since: datetime


class MemberIn(BaseModel):
    user_id: uuid.UUID
    role: Role


class RoleIn(BaseModel):
    role: Role


class UserOption(BaseModel):
    id: str
    name: str
    email: str


def _out(p: Project, org_name: str, role: str | None, is_admin: bool) -> ProjectOut:
    return ProjectOut(id=str(p.id), name=p.name, status=p.status, timezone=p.timezone,
                      organization_id=str(p.organization_id), organization_name=org_name, role=role,
                      can_upload=can_upload(role), can_review=can_review(role, is_admin),
                      can_manage=can_manage(role, is_admin))


@router.get("")
def my_projects(s: DB, user: CurrentUser) -> list[ProjectOut]:
    """Admins see every project; everyone else, the projects where they have a current role."""
    roles = dict(s.execute(select(ProjectMember.project_id, ProjectMember.role)
                           .where(ProjectMember.user_id == user.id, ProjectMember.ended_at.is_(None))).all())
    query = select(Project, Organization.name).join(Organization).order_by(func.lower(Project.name))
    if not user.is_admin:
        query = query.where(Project.id.in_(roles))
    return [_out(p, org, roles.get(p.id), user.is_admin) for p, org in s.execute(query)]


@router.get("/{project_id}")
def get_project(project_id: uuid.UUID, s: DB, user: CurrentUser) -> ProjectOut:
    project, role = project_for(s, project_id, user)
    return _out(project, s.get(Organization, project.organization_id).name, role, user.is_admin)


def _is_org_member(s, org_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    return s.scalar(select(OrganizationMembership.id).where(
        OrganizationMembership.organization_id == org_id, OrganizationMembership.user_id == user_id,
        OrganizationMembership.ended_at.is_(None))) is not None


def _check_candidate(s, org_id: uuid.UUID, user_id: uuid.UUID) -> AppUser:
    user = s.get(AppUser, user_id)
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Usuário inexistente ou inativo.")
    if not _is_org_member(s, org_id, user_id):  # RN-PRJ-08
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "Só entra na equipe quem está vinculado à organização do projeto.")
    return user


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectIn, s: DB, admin: AdminUser) -> ProjectOut:
    org = s.get(Organization, body.organization_id)
    if org is None or org.status != "ACTIVE":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Organização inexistente ou inativa.")
    try:
        tz = check_timezone(body.timezone)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    _check_candidate(s, org.id, body.responsavel_id)

    project = Project(id=uuid.uuid4(), organization_id=org.id, name=body.name, timezone=tz, created_by=admin.id)
    s.add(project)
    s.flush()
    s.add(ProjectMember(project_id=project.id, user_id=body.responsavel_id, role="RESPONSAVEL",
                        started_by=admin.id))
    record_user_action(s, user_id=admin.id, action="project.created", entity_type="project", entity_id=project.id,
                       organization_id=org.id, project_id=project.id,
                       after={"name": body.name, "timezone": tz, "responsavel_id": str(body.responsavel_id)})
    s.commit()
    return _out(project, org.name, _role(s, project.id, admin.id), True)


def _role(s, project_id, user_id) -> str | None:
    return s.scalar(select(ProjectMember.role).where(ProjectMember.project_id == project_id,
                                                     ProjectMember.user_id == user_id,
                                                     ProjectMember.ended_at.is_(None)))


def _managed(s, project_id: uuid.UUID, user: AppUser) -> Project:
    """Locks the project row: team and status changes on one project run one at a time,
    so "at least one Responsável" and the completion check cannot race (RNF-SEC-02)."""
    project_for(s, project_id, user)
    project = s.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if not can_manage(_role(s, project_id, user.id), user.is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o Responsável do projeto ou um Admin faz esta alteração.")
    return project


@router.post("/{project_id}/status")
def change_status(project_id: uuid.UUID, body: StatusIn, s: DB, user: CurrentUser) -> ProjectOut:
    project = _managed(s, project_id, user)
    try:
        check_transition(project.status, body.status)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc

    if body.status in FINAL:
        pending = s.scalar(select(func.count()).where(Occurrence.project_id == project.id,
                                                      Occurrence.status == "AWAITING_REVIEW"))
        if pending:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"Há {pending} ocorrência(s) aguardando revisão; revise antes de encerrar.")  # RN-PRJ-15
        s.execute(update(DeviceAllocation)  # RF-PRJ-09: the system closes them
                  .where(DeviceAllocation.project_id == project.id, DeviceAllocation.deallocated_at.is_(None))
                  .values(deallocated_at=func.now(), end_reason="PROJECT_CLOSED"))

    before = project.status
    project.status, project.status_changed_at = body.status, datetime.now(UTC)
    record_user_action(s, user_id=user.id, action="project.status_changed", entity_type="project",
                       entity_id=project.id, organization_id=project.organization_id, project_id=project.id,
                       before={"status": before}, after={"status": body.status})
    s.commit()
    return get_project(project_id, s, user)


def _team(s, project_id) -> list[tuple[ProjectMember, AppUser]]:
    return list(s.execute(select(ProjectMember, AppUser).join(AppUser, AppUser.id == ProjectMember.user_id)
                          .where(ProjectMember.project_id == project_id, ProjectMember.ended_at.is_(None))
                          .order_by(ProjectMember.role, func.lower(AppUser.name))).tuples())


@router.get("/{project_id}/members")
def list_members(project_id: uuid.UUID, s: DB, user: CurrentUser) -> list[MemberOut]:
    project_for(s, project_id, user)
    return [MemberOut(user_id=str(u.id), name=u.name, email=u.email, role=m.role, since=m.started_at)
            for m, u in _team(s, project_id)]


@router.get("/{project_id}/eligible-users")
def eligible_users(project_id: uuid.UUID, s: DB, user: CurrentUser) -> list[UserOption]:
    """Active users linked to the project's organization and not yet on the team (RN-PRJ-08)."""
    project, role = project_for(s, project_id, user)
    if not can_manage(role, user.is_admin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só o Responsável do projeto ou um Admin gerencia a equipe.")
    on_team = select(ProjectMember.user_id).where(ProjectMember.project_id == project_id,
                                                  ProjectMember.ended_at.is_(None))
    rows = s.scalars(select(AppUser).join(OrganizationMembership, OrganizationMembership.user_id == AppUser.id)
                     .where(OrganizationMembership.organization_id == project.organization_id,
                            OrganizationMembership.ended_at.is_(None), AppUser.status == "ACTIVE",
                            AppUser.id.not_in(on_team))
                     .order_by(func.lower(AppUser.name)))
    return [UserOption(id=str(u.id), name=u.name, email=u.email) for u in rows]


def _change_team(s, project: Project, user: AppUser, target: uuid.UUID, new_role: str | None, action: str):
    """Adds (no current row), changes the role of, or removes (new_role None) one member.
    A change closes the current row and opens a new one, keeping the history."""
    if project.status in FINAL:
        raise HTTPException(status.HTTP_409_CONFLICT, "Projeto concluído ou cancelado: a equipe não muda mais.")
    team = {m.user_id: m for m, _ in _team(s, project.id)}
    current = team.get(target)
    if action == "added" and current:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este usuário já está na equipe.")
    if action != "added" and current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este usuário não está na equipe.")
    if action == "role_changed" and current.role == new_role:
        return

    roles_after = [m.role for uid, m in team.items() if uid != target] + ([new_role] if new_role else [])
    try:
        check_keeps_responsavel(project.status, roles_after)  # RN-PRJ-04/05
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc

    if current:
        current.ended_at, current.ended_by = func.now(), user.id
        s.flush()  # frees the partial unique index before the new row
    if new_role:
        s.add(ProjectMember(project_id=project.id, user_id=target, role=new_role, started_by=user.id))
    record_user_action(s, user_id=user.id, action=f"project.member_{action}", entity_type="project",
                       entity_id=project.id, organization_id=project.organization_id, project_id=project.id,
                       before={"user_id": str(target), "role": current.role} if current else None,
                       after={"user_id": str(target), "role": new_role} if new_role else None)
    s.commit()


@router.post("/{project_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(project_id: uuid.UUID, body: MemberIn, s: DB, user: CurrentUser) -> list[MemberOut]:
    project = _managed(s, project_id, user)
    _check_candidate(s, project.organization_id, body.user_id)
    _change_team(s, project, user, body.user_id, body.role, "added")
    return list_members(project_id, s, user)


@router.patch("/{project_id}/members/{user_id}")
def change_role(project_id: uuid.UUID, user_id: uuid.UUID, body: RoleIn, s: DB, user: CurrentUser) -> list[MemberOut]:
    _change_team(s, _managed(s, project_id, user), user, user_id, body.role, "role_changed")
    return list_members(project_id, s, user)


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(project_id: uuid.UUID, user_id: uuid.UUID, s: DB, user: CurrentUser) -> None:
    _change_team(s, _managed(s, project_id, user), user, user_id, None, "removed")
