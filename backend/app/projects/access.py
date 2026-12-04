"""Project-level permissions (P9, P10)."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.projects.models import Project, ProjectMember
from app.users.models import AppUser


def current_role(s: Session, project_id: uuid.UUID, user_id: uuid.UUID) -> str | None:
    return s.scalar(select(ProjectMember.role).where(ProjectMember.project_id == project_id,
                                                     ProjectMember.user_id == user_id,
                                                     ProjectMember.ended_at.is_(None)))


def project_for(s: Session, project_id: uuid.UUID, user: AppUser) -> tuple[Project, str | None]:
    """The project and the user's current role. Admins see every project; others only their own.
    404 rather than 403, so a non-member cannot tell whether the project exists."""
    project = s.get(Project, project_id)
    role = current_role(s, project_id, user.id) if project else None
    if project is None or (role is None and not user.is_admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projeto não encontrado.")
    return project, role


def can_upload(role: str | None) -> bool:
    return role in ("RESPONSAVEL", "VISUALIZADOR")  # any current member (P9)


def can_review(role: str | None, is_admin: bool) -> bool:
    return is_admin or role == "RESPONSAVEL"  # P10


def can_manage(role: str | None, is_admin: bool) -> bool:
    return is_admin or role == "RESPONSAVEL"  # team and status (P13, P14)


def can_reprocess(role: str | None, is_admin: bool) -> bool:
    return is_admin or role == "RESPONSAVEL"  # P18


CLOSED = ("COMPLETED", "CANCELLED")  # definitive states: no new analyses or reviews (P22)
