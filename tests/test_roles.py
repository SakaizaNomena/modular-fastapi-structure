import sqlite3
from uuid import uuid4


def test_roles_require_admin(client, user_factory):
    headers = user_factory()["headers"]

    assert client.get("/api/v1/roles/", headers=headers).status_code == 403


def test_admin_role_crud(client, admin_factory):
    headers = admin_factory()["headers"]
    nom = f"role-{uuid4().hex[:8]}"

    assert client.get("/api/v1/roles/", headers=headers).status_code == 200

    created = client.post("/api/v1/roles/", json={"nom": nom}, headers=headers)
    assert created.status_code == 200

    role_id = created.json()["id"]
    duplicate = client.post("/api/v1/roles/", json={"nom": nom}, headers=headers)
    assert duplicate.status_code == 409

    assert client.delete(f"/api/v1/roles/{role_id}", headers=headers).status_code == 200


def test_protected_roles(client, admin_factory):
    headers = admin_factory()["headers"]

    roles = {
        role["nom"]: role["id"]
        for role in client.get("/api/v1/roles/", headers=headers).json()
    }

    assert client.delete(
        f"/api/v1/roles/{roles['user']}", headers=headers
    ).status_code == 409
    assert client.delete(
        f"/api/v1/roles/{roles['admin']}", headers=headers
    ).status_code == 409
    assert client.put(
        f"/api/v1/roles/{roles['user']}",
        json={"nom": "renamed-default"},
        headers=headers,
    ).status_code == 409


def test_role_in_use_cannot_be_deleted(
    client, admin_factory, user_factory, db_path
):
    headers = admin_factory()["headers"]
    account = user_factory()

    nom = f"role-{uuid4().hex[:8]}"
    role_id = client.post(
        "/api/v1/roles/", json={"nom": nom}, headers=headers
    ).json()["id"]

    connection = sqlite3.connect(db_path)
    connection.execute(
        "UPDATE users SET role_id = ? WHERE email = ?",
        (role_id, account["email"]),
    )
    connection.commit()
    connection.close()

    response = client.delete(f"/api/v1/roles/{role_id}", headers=headers)
    assert response.status_code == 409
