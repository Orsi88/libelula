import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, UniqueConstraint, false, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now, one_of, pk


class AppUser(Base):
    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = pk()
    email: Mapped[str]
    name: Mapped[str]
    password_hash: Mapped[str]
    must_change_password: Mapped[bool] = mapped_column(server_default=true())
    is_admin: Mapped[bool] = mapped_column(server_default=false())
    status: Mapped[str] = mapped_column(server_default="ACTIVE")
    failed_login_count: Mapped[int] = mapped_column(server_default="0")
    locked_until: Mapped[datetime | None]
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("email"),  # global (RN-ORG-09)
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        one_of("status", ("ACTIVE", "INACTIVE"), "status"),
        CheckConstraint("failed_login_count >= 0", name="failed_login_count"),
    )
