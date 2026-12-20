import os
import tempfile
from pathlib import Path

# Set before importing the app. CI sets TEST_DATABASE_URL to use real PostgreSQL.
# A separate variable means the tests can never wipe the database in DATABASE_URL.
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", f"sqlite:///{Path(_tmp.name, 'test.db').as_posix()}"
)
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hasher  # noqa: E402

PASSWORD = "correct-horse-battery"
PASSWORD_HASH = hasher.hash(PASSWORD)


@pytest.fixture(scope="session", autouse=True)
def database():
    command.upgrade(Config("alembic.ini"), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables(database):
    yield
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())


def login(role: str) -> TestClient:
    email = f"{role}@example.com"
    with SessionLocal() as db:
        db.add(User(email=email, password_hash=PASSWORD_HASH, role=role))
        db.commit()
    client = TestClient(app)
    response = client.post("/auth/token", data={"username": email, "password": PASSWORD})
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    return client


@pytest.fixture
def anonymous():
    return TestClient(app)


@pytest.fixture
def admin():
    return login("admin")


@pytest.fixture
def staff():
    return login("staff")


@pytest.fixture
def product(admin):
    data = {"sku": "TEA-1", "name": "Green tea", "price": "4.50", "stock": 10}
    return admin.post("/products", json=data).json()
