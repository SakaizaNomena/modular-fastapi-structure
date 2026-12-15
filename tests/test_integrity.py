from uuid import uuid4


def test_category_and_product_in_use_cannot_be_deleted(client, user_factory):
    headers = user_factory()["headers"]
    suffix = uuid4().hex[:8]

    category = client.post(
        "/api/v1/categories/",
        json={"nom": f"cat-{suffix}"},
        headers=headers,
    ).json()
    product = client.post(
        "/api/v1/products/",
        json={"name": f"prod-{suffix}", "price": 1},
        headers=headers,
    ).json()

    client.post(
        "/api/v1/stocks/",
        json={
            "count": 2,
            "category_id": category["id"],
            "product_id": product["id"],
        },
        headers=headers,
    )

    assert client.delete(
        f"/api/v1/categories/{category['id']}", headers=headers
    ).status_code == 409
    assert client.delete(
        f"/api/v1/products/{product['id']}", headers=headers
    ).status_code == 409


def test_user_with_data_cannot_be_deleted(client, admin_factory, user_factory):
    admin = admin_factory()
    account = user_factory()

    client.post(
        "/api/v1/products/",
        json={"name": f"prod-{uuid4().hex[:8]}", "price": 1},
        headers=account["headers"],
    )

    response = client.delete(
        f"/api/v1/users/{account['user']['id']}",
        headers=admin["headers"],
    )

    assert response.status_code == 409
