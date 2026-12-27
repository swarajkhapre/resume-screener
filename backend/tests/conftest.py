import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.db import make_engine
from app.main import create_app


@pytest.fixture
def app(tmp_path):
    """A fresh database per test: SQLite, or Postgres when TEST_DATABASE_URL is set (CI runs both)."""
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        engine = make_engine(url)
        with engine.begin() as c:
            c.execute(text("drop schema public cascade"))
            c.execute(text("create schema public"))
        engine.dispose()
    else:
        url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    return create_app(Settings(database_url=url, rate_limits=False, web_dir=tmp_path / "none"))


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def signed_in(app, client):
    """Make a client for a new company."""

    def make(email="hr@acme.example", company="Acme"):
        c = TestClient(app)
        r = c.post("/api/signup", json={"email": email, "password": "correct horse", "company": company})
        assert r.status_code == 201, r.text
        return c

    return make
