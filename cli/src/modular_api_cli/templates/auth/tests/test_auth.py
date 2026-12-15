from uuid import uuid4


def test_register_login_me(client):
    email = f"auth-{uuid4().hex}@example.com"

    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Alice", "email": email, "password": "secret123"},
    )
    assert registered.status_code == 200, registered.text

    body = registered.json()
    assert body["email"] == email
    assert body["role_id"] is not None
    assert body["role_name"] == "user"
    assert "hashed_password" not in body

    assert client.get("/api/v1/auth/me").status_code == 401

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "secret123"},
    )
    assert logged_in.status_code == 200, logged_in.text

    headers = {"Authorization": f"Bearer {logged_in.json()['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers)

    assert me.status_code == 200
    assert me.json()["id"] == body["id"]

    profile = client.get("/api/v1/users/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["id"] == body["id"]


def test_default_user_role_is_reused(client):
    first = client.post(
        "/api/v1/auth/register",
        json={
            "name": "First",
            "email": f"role-first-{uuid4().hex}@example.com",
            "password": "secret123",
        },
    )
    second = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Second",
            "email": f"role-second-{uuid4().hex}@example.com",
            "password": "secret123",
        },
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["role_name"] == "user"
    assert second.json()["role_name"] == "user"
    assert first.json()["role_id"] == second.json()["role_id"]


def test_duplicate_email_rejected(client):
    email = f"duplicate-{uuid4().hex}@example.com"
    payload = {"name": "Duplicate", "email": email, "password": "secret123"}

    assert client.post("/api/v1/auth/register", json=payload).status_code == 200
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_login_wrong_password(client):
    email = f"wrong-{uuid4().hex}@example.com"

    assert client.post(
        "/api/v1/auth/register",
        json={"name": "Wrong", "email": email, "password": "secret123"},
    ).status_code == 200

    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
    )

    assert response.status_code == 401
