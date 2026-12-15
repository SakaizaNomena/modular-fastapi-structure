import os
import shutil
import sqlite3
import tempfile
from pathlib import Path
from uuid import uuid4

_TMP_DIR = Path(tempfile.mkdtemp(prefix="modular-api-tests-"))
_DB_PATH = _TMP_DIR / "test.db"

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_DB_PATH}"
os.environ["UPLOAD_DIR"] = str(_TMP_DIR / "uploads")
os.environ["SECRET_KEY"] = "test-secret-key-0123456789-0123456789-abcd"
os.environ["MAX_UPLOAD_SIZE"] = str(5 * 1024 * 1024)
os.environ["AUTO_MIGRATE"] = "true"

import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture(scope="session")
def client():
    with TestClient(main.app) as test_client:
        yield test_client

    shutil.rmtree(_TMP_DIR, ignore_errors=True)


@pytest.fixture(scope="session")
def db_path() -> Path:
    return _DB_PATH


@pytest.fixture
def user_factory(client):
    def factory(name="Test User", password="secret123", email=None):
        email = email or f"user-{uuid4().hex}@example.com"

        response = client.post(
            "/api/v1/auth/register",
            json={"name": name, "email": email, "password": password},
        )
        assert response.status_code == 200, response.text

        token = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        ).json()["access_token"]

        return {
            "user": response.json(),
            "headers": {"Authorization": f"Bearer {token}"},
            "email": email,
            "password": password,
        }

    return factory


@pytest.fixture
def admin_factory(user_factory, db_path):
    def factory():
        account = user_factory()

        connection = sqlite3.connect(db_path)
        connection.execute(
            "UPDATE users SET role_id = (SELECT id FROM roles WHERE nom = 'admin') "
            "WHERE email = ?",
            (account["email"],),
        )
        connection.commit()
        connection.close()

        return account

    return factory
