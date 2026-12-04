import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.audit.service import record_user_action
from app.auth.deps import DB, AdminUser
from app.organizations.models import Organization, OrganizationMembership
from app.projects.models import Project, ProjectMember
from app.schemas import Name
from app.users.models import AppUser

router = APIRouter(prefix="/organizations", tags=["organizations"])


class OrgOut(BaseModel):
    id: str
    name: str
    status: str
    members: int
    projects: int


class OrgIn(BaseModel):
    name: Name


class OrgPatch(BaseModel):
    name: Name | None = None
    status: Literal["ACTIVE", "INACTIVE"] | None = None


class MemberOut(BaseModel):
    user_id: str
    name: str
    email: str
    status: str
    since: datetime


class MemberIn(BaseModel):
    user_id: uuid.UUID


def _current(org_id):
    return (OrganizationMembership.organization_id == org_id, OrganizationMembership.ended_at.is_(None))


def _out(s, org: Organization) -> OrgOut:
    members = s.scalar(select(func.count()).where(*_current(org.id)))
    projects = s.scalar(select(func.count()).where(Project.organization_id == org.id))
    return OrgOut(id=str(org.id), name=org.name, status=org.status, members=members, projects=projects)


def _org(s, org_id: uuid.UUID) -> Organization:
    org = s.get(Organization, org_id)
    if org is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organização não encontrada.")
    return org


@router.get("")
def list_organizations(s: DB, _: AdminUser) -> list[OrgOut]:
    return [_out(s, o) for o in s.scalars(select(Organization).order_by(func.lower(Organization.name)))]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_organization(body: OrgIn, s: DB, admin: AdminUser) -> OrgOut:
    org = Organization(id=uuid.uuid4(), name=body.name)
    s.add(org)
    record_user_action(s, user_id=admin.id, action="organization.created", entity_type="organization",
                       entity_id=org.id, organization_id=org.id, after={"name": body.name})
    s.commit()
    return _out(s, org)


@router.patch("/{org_id}")
def update_organization(org_id: uuid.UUID, body: OrgPatch, s: DB, admin: AdminUser) -> OrgOut:
    org = _org(s, org_id)
    before = {"name": org.name, "status": org.status}
    org.name = body.name or org.name
    org.status = body.status or org.status  # projects keep their own status either way (RN-ORG-05/08)
    after = {"name": org.name, "status": org.status}
    if after != before:
        record_user_action(s, user_id=admin.id, action="organization.updated", entity_type="organization",
                           entity_id=org.id, organization_id=org.id, before=before, after=after)
    s.commit()
    return _out(s, org)


@router.get("/{org_id}/members")
def list_members(org_id: uuid.UUID, s: DB, _: AdminUser) -> list[MemberOut]:
    _org(s, org_id)
    rows = s.execute(select(OrganizationMembership.started_at, AppUser)
                     .join(AppUser, AppUser.id == OrganizationMembership.user_id)
                     .where(*_current(org_id)).order_by(func.lower(AppUser.name)))
    return [MemberOut(user_id=str(u.id), name=u.name, email=u.email, status=u.status, since=since)
            for since, u in rows]


@router.post("/{org_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(org_id: uuid.UUID, body: MemberIn, s: DB, admin: AdminUser) -> list[MemberOut]:
    org = _org(s, org_id)
    user = s.get(AppUser, body.user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado.")
    if s.scalar(select(OrganizationMembership.id).where(*_current(org_id),
                                                        OrganizationMembership.user_id == user.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este usuário já está vinculado à organização.")
    membership = OrganizationMembership(id=uuid.uuid4(), organization_id=org.id, user_id=user.id,
                                        started_by=admin.id)
    s.add(membership)
    record_user_action(s, user_id=admin.id, action="organization.member_added", entity_type="organization_membership",
                       entity_id=membership.id, organization_id=org.id, after={"user_id": str(user.id)})
    s.commit()
    return list_members(org_id, s, admin)


@router.delete("/{org_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_member(org_id: uuid.UUID, user_id: uuid.UUID, s: DB, admin: AdminUser) -> None:
    membership = s.scalar(select(OrganizationMembership).where(*_current(org_id),
                                                               OrganizationMembership.user_id == user_id)
                          .with_for_update())
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vínculo não encontrado.")
    # P17: someone still on a team of this organization would break RN-PRJ-08 after the fact
    teams = s.scalars(select(Project.name).join(ProjectMember)
                      .where(Project.organization_id == org_id, ProjectMember.user_id == user_id,
                             ProjectMember.ended_at.is_(None))).all()
    if teams:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Remova o usuário das equipes antes: {', '.join(sorted(teams))}.")
    membership.ended_at, membership.ended_by = func.now(), admin.id
    record_user_action(s, user_id=admin.id, action="organization.member_ended", entity_type="organization_membership",
                       entity_id=membership.id, organization_id=org_id, before={"user_id": str(user_id)})
    s.commit()
