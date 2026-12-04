import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select, update

from app.audit.service import record_user_action
from app.auth.deps import DB, AdminUser
from app.auth.models import UserSession
from app.auth.security import hash_password, temporary_password
from app.organizations.models import Organization, OrganizationMembership
from app.schemas import Email, Name
from app.users.models import AppUser

router = APIRouter(prefix="/users", tags=["users"])


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    is_admin: bool
    status: str
    must_change_password: bool
    organizations: list[str]
    temporary_password: str | None = None  # shown once, on creation or reactivation


class UserIn(BaseModel):
    email: Email
    name: Name
    is_admin: bool = False


class UserPatch(BaseModel):
    name: Name | None = None
    is_admin: bool | None = None
    status: Literal["ACTIVE", "INACTIVE"] | None = None


def _out(s, user: AppUser, temporary: str | None = None) -> UserOut:
    orgs = s.scalars(select(Organization.name).join(OrganizationMembership)
                     .where(OrganizationMembership.user_id == user.id, OrganizationMembership.ended_at.is_(None))
                     .order_by(Organization.name)).all()
    return UserOut(id=str(user.id), email=user.email, name=user.name, is_admin=user.is_admin, status=user.status,
                   must_change_password=user.must_change_password, organizations=list(orgs),
                   temporary_password=temporary)


@router.get("")
def list_users(s: DB, _: AdminUser) -> list[UserOut]:
    return [_out(s, u) for u in s.scalars(select(AppUser).order_by(func.lower(AppUser.name)))]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(body: UserIn, s: DB, admin: AdminUser) -> UserOut:
    if s.scalar(select(AppUser.id).where(AppUser.email == body.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um usuário com este e-mail.")  # RN-ORG-09
    password = temporary_password()
    user = AppUser(id=uuid.uuid4(), email=body.email, name=body.name, is_admin=body.is_admin,
                   password_hash=hash_password(password), must_change_password=True)
    s.add(user)
    record_user_action(s, user_id=admin.id, action="user.created", entity_type="app_user", entity_id=user.id,
                       after={"email": body.email, "name": body.name, "is_admin": body.is_admin})
    s.commit()
    return _out(s, user, password)


@router.patch("/{user_id}")
def update_user(user_id: uuid.UUID, body: UserPatch, s: DB, admin: AdminUser) -> UserOut:
    user = s.scalar(select(AppUser).where(AppUser.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado.")
    before = {"name": user.name, "is_admin": user.is_admin, "status": user.status}

    loses_admin = user.is_admin and user.status == "ACTIVE" and (body.is_admin is False or body.status == "INACTIVE")
    if loses_admin:
        # Lock the other active admins so two concurrent changes cannot remove the last one (RN-ORG-15/16)
        others = s.scalars(select(AppUser.id).where(AppUser.is_admin, AppUser.status == "ACTIVE",
                                                    AppUser.id != user.id).with_for_update()).all()
        if not others:
            raise HTTPException(status.HTTP_409_CONFLICT, "Este é o último Admin ativo; promova outro antes.")

    temporary = None
    if body.name is not None:
        user.name = body.name
    if body.is_admin is not None:
        user.is_admin = body.is_admin
    if body.status == "INACTIVE" and user.status == "ACTIVE":
        user.status = "INACTIVE"  # loses access at once, even with a valid token (RN-ORG-12)
        s.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
                  .values(revoked_at=func.now()))
    elif body.status == "ACTIVE" and user.status == "INACTIVE":
        temporary = temporary_password()  # P16: reactivation always issues a new temporary password
        user.status, user.must_change_password = "ACTIVE", True
        user.password_hash, user.failed_login_count, user.locked_until = hash_password(temporary), 0, None

    after = {"name": user.name, "is_admin": user.is_admin, "status": user.status}
    if after != before or temporary:
        record_user_action(s, user_id=admin.id, action="user.updated", entity_type="app_user", entity_id=user.id,
                           before=before, after={**after, "new_temporary_password": bool(temporary)})
    s.commit()
    return _out(s, user, temporary)
