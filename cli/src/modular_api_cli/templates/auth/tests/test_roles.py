import asyncio
from uuid import uuid4

import pytest

from main import app
from src.core.exceptions import ForbiddenException
from src.modules.auth.dependencies import require_admin
from src.modules.users.entity import User

ADMIN = User(
    id=1,
    name="Admin",
    email="admin@example.com",
    hashed_password="not-used",
    role_id=2,
    role_name="admin",
)
REGULAR = User(
    id=2,
    name="Regular",
    email="regular@example.com",
    hashed_password="not-used",
    role_id=1,
    role_name="user",
)


def _login_headers(client) -> dict[str, str]:
    email = f"roles-{uuid4().hex}@example.com"
    password = "secret123"

    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Roles", "email": email, "password": password},
    )
    assert registered.status_code == 200, registered.text

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert logged_in.status_code == 200, logged_in.text

    return {
        "Authorization": f"Bearer {logged_in.json()['access_token']}"
    }


def _as_admin() -> None:
    app.dependency_overrides[require_admin] = lambda: ADMIN


def _clear_admin() -> None:
    app.dependency_overrides.pop(require_admin, None)


def test_require_admin_checks_role():
    assert asyncio.run(require_admin(ADMIN)) is ADMIN

    with pytest.raises(ForbiddenException):
        asyncio.run(require_admin(REGULAR))


def test_roles_require_admin(client):
    assert client.get("/api/v1/roles/").status_code == 401
    headers = _login_headers(client)
    assert client.get("/api/v1/roles/", headers=headers).status_code == 403


def test_admin_can_manage_roles(client):
    _as_admin()

    try:
        name = f"editor-{uuid4().hex[:8]}"
        created = client.post(
            "/api/v1/roles/",
            json={"name": name, "description": "Editor"},
        )
        assert created.status_code == 200, created.text

        role = created.json()
        role_id = role["id"]
        assert role["name"] == name
        assert role["description"] == "Editor"

        listed = client.get("/api/v1/roles/", params={"limit": 100})
        assert listed.status_code == 200, listed.text
        page = listed.json()
        assert page["total"] >= 1
        assert any(item["id"] == role_id for item in page["items"])

        fetched = client.get(f"/api/v1/roles/{role_id}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == role_id

        updated = client.put(
            f"/api/v1/roles/{role_id}",
            json={"description": "Updated"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["description"] == "Updated"

        duplicate = client.post("/api/v1/roles/", json={"name": name})
        assert duplicate.status_code == 409

        empty = client.post("/api/v1/roles/", json={"name": "   "})
        assert empty.status_code == 400

        deleted = client.delete(f"/api/v1/roles/{role_id}")
        assert deleted.status_code == 200
        assert deleted.json() is True

        missing = client.get(f"/api/v1/roles/{role_id}")
        assert missing.status_code == 404
    finally:
        _clear_admin()


def test_builtin_roles_are_protected(client):
    _as_admin()

    try:
        listed = client.get("/api/v1/roles/", params={"limit": 100})
        assert listed.status_code == 200, listed.text
        user_role = next(
            item for item in listed.json()["items"] if item["name"] == "user"
        )

        deleted = client.delete(f"/api/v1/roles/{user_role['id']}")
        assert deleted.status_code == 409

        renamed = client.put(
            f"/api/v1/roles/{user_role['id']}",
            json={"name": "renamed"},
        )
        assert renamed.status_code == 409
    finally:
        _clear_admin()
