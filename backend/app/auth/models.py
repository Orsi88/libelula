import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped

from app.db import Base, now, pk, ref


class UserSession(Base):
    """Refresh session (7 days). The 30-minute access token is not stored."""
    __tablename__ = "user_session"

    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = ref("app_user.id")
    refresh_token_hash: Mapped[str]
    created_at: Mapped[datetime] = now()
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]  # logout (RN-AUTH-10)

    __table_args__ = (
        UniqueConstraint("refresh_token_hash"),
        CheckConstraint("expires_at > created_at", name="expires_after_creation"),
    )


class PasswordResetToken(Base):
    """Single use, valid for 1 hour (decision P6)."""
    __tablename__ = "password_reset_token"

    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = ref("app_user.id")
    token_hash: Mapped[str]
    created_at: Mapped[datetime] = now()
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]

    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("expires_at > created_at", name="expires_after_creation"),
    )
