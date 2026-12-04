"""Who is calling. Checked on every request, so an inactivated user loses access at once (RN-ORG-12)."""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.security import read_access_token
from app.session import get_session
from app.users.models import AppUser

_bearer = HTTPBearer(auto_error=False)

DB = Annotated[Session, Depends(get_session)]


def user_even_with_temporary_password(
        s: DB, cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> AppUser:
    user_id = read_access_token(cred.credentials) if cred else None
    user = s.get(AppUser, user_id) if user_id else None
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada.",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


def current_user(user: Annotated[AppUser, Depends(user_even_with_temporary_password)]) -> AppUser:
    """Every route except changing the password: a temporary password must be changed first (RN-AUTH-02)."""
    if user.must_change_password:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Troque a senha temporária para continuar.")
    return user


CurrentUser = Annotated[AppUser, Depends(current_user)]


def admin_user(user: CurrentUser) -> AppUser:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só um Admin faz esta operação.")
    return user


AdminUser = Annotated[AppUser, Depends(admin_user)]
