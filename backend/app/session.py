"""Database engine and the per-request session dependency."""
from collections.abc import Iterator
from functools import cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.all_models  # noqa: F401  every table must be known before a flush (FKs across modules)
from app.config import settings


@cache
def session_factory() -> sessionmaker[Session]:
    return sessionmaker(create_engine(settings().database_url, pool_pre_ping=True), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, rolled back if the request fails."""
    with session_factory()() as session:
        yield session
