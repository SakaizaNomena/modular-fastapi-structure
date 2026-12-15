from src.core.config import settings

PNG = b"\x89PNG\r\n\x1a\n" + b"fake-image-bytes"


def upload(client, headers, name="image.png", content=PNG, content_type="image/png"):
    return client.post(
        "/api/v1/images/",
        files={"file": (name, content, content_type)},
        headers=headers,
    )


def test_upload_requires_auth(client):
    response = upload(client, headers={})

    assert response.status_code == 401


def test_reject_non_image(client, user_factory):
    headers = user_factory()["headers"]

    response = upload(
        client, headers, name="note.txt", content=b"hello", content_type="text/plain"
    )

    assert response.status_code == 400


def test_upload_list_fetch_delete(client, user_factory):
    account = user_factory()
    headers = account["headers"]

    uploaded = upload(client, headers)
    assert uploaded.status_code == 200

    image = uploaded.json()
    assert image["user_id"] == account["user"]["id"]
    assert image["size"] == len(PNG)

    listing = client.get("/api/v1/images/", headers=headers).json()
    assert [item["id"] for item in listing] == [image["id"]]

    fetched = client.get(f"/api/v1/images/{image['id']}/file", headers=headers)
    assert fetched.status_code == 200
    assert fetched.content == PNG

    assert client.delete(
        f"/api/v1/images/{image['id']}", headers=headers
    ).status_code == 200
    assert client.get(
        f"/api/v1/images/{image['id']}", headers=headers
    ).status_code == 404


def test_image_isolation(client, user_factory):
    owner = user_factory()
    other = user_factory()

    image = upload(client, owner["headers"]).json()

    assert client.get("/api/v1/images/", headers=other["headers"]).json() == []
    assert client.get(
        f"/api/v1/images/{image['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/images/{image['id']}/file", headers=other["headers"]
    ).status_code == 404
    assert client.delete(
        f"/api/v1/images/{image['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.put(
        "/api/v1/users/me/image",
        json={"image_id": image["id"]},
        headers=other["headers"],
    ).status_code == 404


def test_upload_too_large(client, user_factory, monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE", 64)
    headers = user_factory()["headers"]

    response = upload(client, headers, name="big.png", content=b"x" * 128)

    assert response.status_code == 413
    assert client.get("/api/v1/images/", headers=headers).json() == []


def test_delete_image_clears_references(client, user_factory):
    headers = user_factory()["headers"]
    image = upload(client, headers).json()

    client.put(
        "/api/v1/users/me/image",
        json={"image_id": image["id"]},
        headers=headers,
    )
    product = client.post(
        "/api/v1/products/",
        json={"name": "Image product", "price": 1.0, "image_id": image["id"]},
        headers=headers,
    ).json()

    assert client.delete(
        f"/api/v1/images/{image['id']}", headers=headers
    ).status_code == 200

    assert client.get(
        "/api/v1/users/me", headers=headers
    ).json()["image_id"] is None
    assert client.get(
        f"/api/v1/products/{product['id']}", headers=headers
    ).json()["image_id"] is None


def test_update_and_clear_my_image(client, user_factory):
    headers = user_factory()["headers"]
    image = upload(client, headers).json()

    updated = client.put(
        "/api/v1/users/me/image",
        json={"image_id": image["id"]},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["image_id"] == image["id"]

    cleared = client.put(
        "/api/v1/users/me/image",
        json={"image_id": None},
        headers=headers,
    )
    assert cleared.status_code == 200
    assert cleared.json()["image_id"] is None
