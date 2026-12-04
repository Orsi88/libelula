"""Settings read from the environment (.env, see .env.example). Nothing secret lives in the repository.

Each value is read when used, so a tool that needs only the database (Alembic) does not require the S3 keys.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# The repository's .env, when present; variables already set in the environment win
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"Missing environment variable {name} (see .env.example)")
    return value


class Settings:
    database_url = property(lambda self: _env("DATABASE_URL"))
    redis_url = property(lambda self: _env("REDIS_URL", "redis://localhost:6379/0"))
    s3_endpoint = property(lambda self: _env("S3_ENDPOINT", "http://localhost:9000"))
    s3_access_key = property(lambda self: _env("S3_ACCESS_KEY"))
    s3_secret_key = property(lambda self: _env("S3_SECRET_KEY"))
    s3_bucket_images = property(lambda self: _env("S3_BUCKET_IMAGES", "libelula-images"))
    s3_bucket_models = property(lambda self: _env("S3_BUCKET_MODELS", "libelula-models"))
    jwt_secret = property(lambda self: _env("JWT_SECRET"))


_settings = Settings()


def settings() -> Settings:
    return _settings
