from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

import app.all_models  # noqa: F401
from app.db import Base
from app.main import app
from app.worker.tasks import decide


def test_health():
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def test_every_table_is_registered():
    assert len(Base.metadata.tables) == 18


def test_decide_compares_the_stored_confidence():
    # 0.89996 is stored as 0.9000, so it must count as reaching a 0.900 threshold
    assert decide({"crack": 0.89996, "no_crack": 0.10004}, "crack", Decimal("0.900")) == (
        "crack", Decimal("0.9000"), True)
    assert decide({"crack": 0.2, "no_crack": 0.8}, "crack", Decimal("0.500")) == (
        "no_crack", Decimal("0.2000"), False)
    with pytest.raises(ValueError):
        decide({"a": 1.0}, "crack", Decimal("0.5"))


@pytest.mark.parametrize("method,path", [("get", "/api/projects"), ("get", "/api/auth/me"),
                                         ("post", "/api/projects/00000000-0000-0000-0000-000000000000/images")])
def test_protected_routes_reject_missing_token(monkeypatch, method, path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:y@localhost:1/none")  # never reached
    assert getattr(TestClient(app), method)(path).status_code == 401
