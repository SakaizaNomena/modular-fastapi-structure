from uuid import uuid4


def test_register_login_me(client):
    email = f"auth-{uuid4().hex}@example.com"

    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Alice", "email": email, "password": "secret123"},
    )
    assert registered.status_code == 200

    body = registered.json()
    assert body["email"] == email
    assert body["role_id"] is not None
    assert body["image_id"] is None

    assert client.get("/api/v1/auth/me").status_code == 401

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "secret123"},
    )
    assert logged_in.status_code == 200

    headers = {"Authorization": f"Bearer {logged_in.json()['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers)

    assert me.status_code == 200
    assert me.json()["id"] == body["id"]


def test_duplicate_email_rejected(client, user_factory):
    account = user_factory()

    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Duplicate",
            "email": account["email"],
            "password": "secret123",
        },
    )

    assert response.status_code == 409


def test_login_wrong_password(client, user_factory):
    account = user_factory()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": account["email"], "password": "wrong-password"},
    )

    assert response.status_code == 401
