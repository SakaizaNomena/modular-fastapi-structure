from uuid import uuid4


def test_catalog_isolation(client, user_factory):
    owner = user_factory()
    other = user_factory()
    suffix = uuid4().hex[:8]

    category = client.post(
        "/api/v1/categories/",
        json={"nom": f"cat-{suffix}"},
        headers=owner["headers"],
    )
    product = client.post(
        "/api/v1/products/",
        json={"name": f"prod-{suffix}", "price": 1.5},
        headers=owner["headers"],
    )
    assert category.status_code == 200
    assert product.status_code == 200

    category_id = category.json()["id"]
    product_id = product.json()["id"]

    assert client.get(
        "/api/v1/categories/", headers=other["headers"]
    ).json() == []
    assert client.get(
        "/api/v1/products/name",
        params={"name": suffix},
        headers=other["headers"],
    ).json() == []
    assert client.get(
        f"/api/v1/categories/{category_id}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/products/{product_id}", headers=other["headers"]
    ).status_code == 404

    stock = client.post(
        "/api/v1/stocks/",
        json={
            "count": 1,
            "category_id": category_id,
            "product_id": product_id,
        },
        headers=owner["headers"],
    )
    assert stock.status_code == 200

    assert client.get("/api/v1/stocks/", headers=other["headers"]).json() == []
    assert client.get(
        f"/api/v1/stocks/{stock.json()['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.post(
        "/api/v1/stocks/",
        json={
            "count": 1,
            "category_id": category_id,
            "product_id": product_id,
        },
        headers=other["headers"],
    ).status_code == 404
