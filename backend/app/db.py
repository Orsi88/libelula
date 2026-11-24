"""Declarative base and column helpers shared by every module (docs/data-model.md section 1)."""
import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, MetaData, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    })
    type_annotation_map = {
        uuid.UUID: UUID(as_uuid=True),
        datetime: DateTime(timezone=True),  # timestamptz, UTC (RNF-DATA-02)
        date: Date,
        str: Text,
        dict: JSONB,
        list: JSONB,
    }


def pk():
    return mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


def ref(target: str):
    """FK that never cascades: nothing with history is physically deleted."""
    return mapped_column(ForeignKey(target, ondelete="RESTRICT"))


def now():
    return mapped_column(server_default=func.now())


def one_of(column: str, values, name: str) -> CheckConstraint:
    """Domain state as text + CHECK, never a native ENUM (RNF-MNT-04)."""
    return CheckConstraint(f"{column} IN ({', '.join(repr(v) for v in values)})", name=name)
