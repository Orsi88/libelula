from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select, update

from app.auth.deps import DB, user_even_with_temporary_password
from app.auth.models import UserSession
from app.auth.security import (REFRESH_TTL, after_failure, create_access_token, hash_password, is_locked,
                               new_refresh_token, token_hash, verify_password)
from app.users.models import AppUser

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID = "E-mail ou senha incorretos."


class LoginIn(BaseModel):
    email: str
    password: str


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    must_change_password: bool


class RefreshIn(BaseModel):
    refresh_token: str


class AccessOut(BaseModel):
    access_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class MeOut(BaseModel):
    id: str
    email: str
    name: str
    is_admin: bool
    must_change_password: bool


@router.post("/login")
def login(body: LoginIn, s: DB) -> TokensOut:
    now = datetime.now(UTC)
    user = s.scalar(select(AppUser).where(AppUser.email == body.email.strip().lower()).with_for_update())
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _INVALID)
    if is_locked(user.locked_until, now):
        raise HTTPException(status.HTTP_423_LOCKED, "Conta bloqueada por tentativas seguidas. Tente em 15 minutos.")
    if not verify_password(user.password_hash, body.password):
        user.failed_login_count, user.locked_until = after_failure(user.failed_login_count, now)
        s.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _INVALID)

    user.failed_login_count, user.locked_until = 0, None  # RN-AUTH-06
    refresh = new_refresh_token()
    s.add(UserSession(user_id=user.id, refresh_token_hash=token_hash(refresh), created_at=now,
                      expires_at=now + REFRESH_TTL))
    s.commit()
    return TokensOut(access_token=create_access_token(user.id, now), refresh_token=refresh,
                     must_change_password=user.must_change_password)


@router.post("/refresh")
def refresh(body: RefreshIn, s: DB) -> AccessOut:
    session = s.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_hash(body.refresh_token),
                                                 UserSession.revoked_at.is_(None),
                                                 UserSession.expires_at > func.now()))
    user = s.get(AppUser, session.user_id) if session else None
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão expirada. Entre novamente.")
    return AccessOut(access_token=create_access_token(user.id))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshIn, s: DB) -> None:
    """Revokes the refresh session (RN-AUTH-10). Idempotent: an unknown token is not an error."""
    s.execute(update(UserSession)
              .where(UserSession.refresh_token_hash == token_hash(body.refresh_token), UserSession.revoked_at.is_(None))
              .values(revoked_at=func.now()))
    s.commit()


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: ChangePasswordIn, s: DB,
                    user: Annotated[AppUser, Depends(user_even_with_temporary_password)]) -> None:
    # ponytail: no password policy yet; spec v1.1 is not in the repository, add its rule when it is
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A senha atual está incorreta.")
    if not body.new_password.strip() or body.new_password == body.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Escolha uma senha nova, diferente da atual.")
    user.password_hash, user.must_change_password = hash_password(body.new_password), False
    s.commit()


@router.get("/me")
def me(user: Annotated[AppUser, Depends(user_even_with_temporary_password)]) -> MeOut:
    return MeOut(id=str(user.id), email=user.email, name=user.name, is_admin=user.is_admin,
                 must_change_password=user.must_change_password)
