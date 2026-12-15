from uuid import uuid4


def test_users_management_is_admin_only(client, user_factory):
    account = user_factory()
    headers = account["headers"]
    user_id = account["user"]["id"]

    assert client.get("/api/v1/users/", headers=headers).status_code == 403
    assert client.get(f"/api/v1/users/{user_id}", headers=headers).status_code == 403
    assert client.put(
        f"/api/v1/users/{user_id}", json={"name": "X"}, headers=headers
    ).status_code == 403
    assert client.delete(f"/api/v1/users/{user_id}", headers=headers).status_code == 403
    assert client.post(
        "/api/v1/users/",
        json={
            "name": "X",
            "email": f"x-{uuid4().hex}@example.com",
            "password": "secret123",
        },
        headers=headers,
    ).status_code == 403


def test_admin_can_list_and_update(client, admin_factory, user_factory):
    admin = admin_factory()
    target = user_factory()

    listing = client.get("/api/v1/users/", headers=admin["headers"])
    assert listing.status_code == 200

    response = client.put(
        f"/api/v1/users/{target['user']['id']}",
        json={"name": "Renamed"},
        headers=admin["headers"],
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"


def test_me_endpoints(client, user_factory):
    account = user_factory()
    headers = account["headers"]

    me = client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["id"] == account["user"]["id"]

    updated = client.put(
        "/api/v1/users/me",
        json={"name": "Self Service"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Self Service"

    assert client.get("/api/v1/users/me").status_code == 401
