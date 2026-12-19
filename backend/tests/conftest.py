import os
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Configure isolated test environment before importing app
_tmp_dir = tempfile.mkdtemp(prefix="unifiedcare_test_")
os.environ["APP_ENV"] = "development"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test.db'}"
os.environ["LOCAL_STORAGE_PATH"] = str(Path(_tmp_dir) / "private_storage")

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database.session import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed_care_loop import seed_care_loop_data  # noqa: E402
from app.services.seed_demo import seed_demo_data  # noqa: E402
from app.services.seed_features import seed_feature_data  # noqa: E402

TEST_ENGINE = create_engine(
    os.environ["DATABASE_URL"],
    connect_args={"check_same_thread": False},
    future=True,
)


@event.listens_for(TEST_ENGINE, "connect")
def _sqlite_fk(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE, future=True)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=TEST_ENGINE)
    db = TestingSessionLocal()
    try:
        seed_demo_data(db)
        seed_feature_data(db)
        seed_care_loop_data(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture()
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def auth_headers(client: TestClient, email: str, password: str = "DemoPass#2026") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

