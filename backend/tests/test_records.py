"""Customers, products and categories."""

import pytest

from app.models import AuditLog


@pytest.fixture
def admin(world):
    return world.person("admin@example.com", world.everfine, "company_admin")


@pytest.fixture
def base(world):
    return f"/api/v1/companies/{world.everfine.id}"


def product(**fields) -> dict:
    return {"kind": "product", "name": "Tote bag", "tax_category": "standard"} | fields


@pytest.mark.parametrize(
    ("role", "customers", "products"),
    [
        ("company_admin", True, True),
        ("manager", True, True),
        ("accountant", True, False),
        ("sales", True, False),
        ("viewer", False, False),
    ],
)
def test_what_each_role_can_change(world, admin, base, role, customers, products):
    headers = world.person("someone@example.com", world.everfine, role)
    call = world.client

    customer = call.post(f"{base}/customers", headers=admin, json={"name": "C"}).json()
    item = call.post(f"{base}/products", headers=admin, json=product()).json()
    category = call.post(f"{base}/categories", headers=admin, json={"name": "Bags"}).json()
    for path in ("customers", "products", "categories"):
        assert call.get(f"{base}/{path}", headers=headers).status_code == 200

    def allowed(response) -> bool:
        assert response.status_code in (200, 201, 204, 403)
        return response.status_code != 403

    name = {"name": "New"}
    c_url, p_url = f"{base}/customers", f"{base}/products"
    k_url = f"{base}/categories"
    assert allowed(call.post(c_url, headers=headers, json=name)) == customers
    assert allowed(call.patch(f"{c_url}/{customer['id']}", headers=headers, json=name)) == customers
    assert allowed(call.post(p_url, headers=headers, json=product())) == products
    assert allowed(call.patch(f"{p_url}/{item['id']}", headers=headers, json=name)) == products
    assert allowed(call.post(k_url, headers=headers, json=name)) == products
    assert allowed(call.delete(f"{k_url}/{category['id']}", headers=headers)) == products


def test_customer_create_edit_and_deactivate(world, admin, base):
    created = world.client.post(
        f"{base}/customers",
        headers=admin,
        json={"name": "  Test Customer ", "email": "", "billing_address": "Line 1\nLine 2"},
    )
    assert created.status_code == 201
    customer = created.json()
    assert customer["name"] == "Test Customer"
    assert customer["email"] is None
    assert customer["billing_address"] == "Line 1\nLine 2"

    url = f"{base}/customers/{customer['id']}"
    changed = world.client.patch(url, headers=admin, json={"phone": "111"}).json()
    assert (changed["phone"], changed["name"]) == ("111", "Test Customer")

    world.client.patch(url, headers=admin, json={"is_active": False})
    assert world.client.get(f"{base}/customers", headers=admin).json()["total"] == 0
    inactive = {"status": "inactive"}
    listed = world.client.get(f"{base}/customers", headers=admin, params=inactive).json()
    assert listed["items"][0]["id"] == customer["id"]
    # Still there for the documents that will refer to it.
    assert world.client.get(url, headers=admin).status_code == 200
    assert world.client.delete(url, headers=admin).status_code == 405
    assert world.actions()[-3:] == ["customer.created", "customer.updated", "customer.updated"]


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"name": "  "},
        {"name": "A", "email": "nope"},
        {"name": "A", "ntn": "1" * 51},
        {"name": "A", "company_id": "7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0a01"},
    ],
)
def test_invalid_customers_are_refused(world, admin, base, data):
    response = world.client.post(f"{base}/customers", headers=admin, json=data)
    assert response.status_code == 422


@pytest.mark.parametrize("path", ["customers", "products"])
def test_a_name_cannot_be_cleared(world, admin, base, path):
    body = product() if path == "products" else {"name": "A"}
    made = world.client.post(f"{base}/{path}", headers=admin, json=body).json()
    for name in ("", None):
        url = f"{base}/{path}/{made['id']}"
        assert world.client.patch(url, headers=admin, json={"name": name}).status_code == 422


def test_customer_search(world, admin, base):
    for name, business in (("Ali", "100% Paper"), ("Sara", "Paper_House"), ("Omar", None)):
        body = {"name": name, "business_name": business, "ntn": f"NTN-{name}"}
        world.client.post(f"{base}/customers", headers=admin, json=body)

    def found(text: str) -> list[str]:
        response = world.client.get(f"{base}/customers", headers=admin, params={"search": text})
        return [item["name"] for item in response.json()["items"]]

    assert found("") == ["Ali", "Omar", "Sara"]
    assert found("PAPER") == ["Ali", "Sara"]
    assert found("paper sara") == ["Sara"]
    assert found("ntn-omar") == ["Omar"]
    # Wildcards are ordinary characters.
    assert found("%") == ["Ali"]
    assert found("_") == ["Sara"]
    assert found("' OR 1=1 --") == []


def test_lists_are_paged(world, admin, base):
    for number in range(27):
        body = {"name": f"C{number:02}"}
        world.client.post(f"{base}/customers", headers=admin, json=body)

    def page(number):
        params = {"page": number}
        return world.client.get(f"{base}/customers", headers=admin, params=params)

    assert page(1).json()["total"] == 27
    assert len(page(1).json()["items"]) == 25
    assert [item["name"] for item in page(2).json()["items"]] == ["C25", "C26"]
    assert page(3).json() == {"items": [], "total": 27}
    assert page(0).status_code == 422


def test_product_with_category_and_exact_price(world, admin, base):
    bags = world.client.post(f"{base}/categories", headers=admin, json={"name": "Bags"}).json()
    body = product(category_id=bags["id"], default_price="999999999999.99", unit="pcs", sku="B-1")
    created = world.client.post(f"{base}/products", headers=admin, json=body)

    assert created.status_code == 201
    item = created.json()
    assert item["default_price"] == "999999999999.99"
    assert item["category"] == bags

    url = f"{base}/products/{item['id']}"
    changed = world.client.patch(
        url, headers=admin, json={"category_id": None, "default_price": "10.5"}
    ).json()
    assert changed["category"] is None
    assert changed["default_price"] == "10.50"
    entry = world.session.query(AuditLog).order_by(AuditLog.created_at.desc()).first()
    assert entry.details == {
        "category": {"from": "Bags", "to": None},
        "default_price": {"from": "999999999999.99", "to": "10.50"},
    }


def test_saving_the_same_price_is_not_a_change(world, admin, base):
    made = world.client.post(
        f"{base}/products", headers=admin, json=product(default_price="10.00")
    ).json()
    before = world.actions()
    url = f"{base}/products/{made['id']}"
    world.client.patch(url, headers=admin, json={"default_price": "10"})
    assert world.actions() == before


@pytest.mark.parametrize(
    "fields",
    [
        {"default_price": "-1"},
        {"default_price": "1.234"},
        {"default_price": "NaN"},
        {"default_price": "1000000000000"},
        {"kind": "other"},
        {"kind": ""},
        {"tax_category": "17%"},
        {"name": ""},
    ],
)
def test_invalid_products_are_refused(world, admin, base, fields):
    response = world.client.post(f"{base}/products", headers=admin, json=product(**fields))
    assert response.status_code == 422


def test_sku_is_unique_within_a_company_only(world, admin, base):
    def add(url, headers, sku):
        return world.client.post(f"{url}/products", headers=headers, json=product(sku=sku))

    first = add(base, admin, "BAG-1")
    assert first.status_code == 201
    assert add(base, admin, "bag-1").status_code == 409
    assert add(base, admin, None).status_code == 201
    assert add(base, admin, "").status_code == 201
    hashir = f"/api/v1/companies/{world.hashir.id}"
    assert add(hashir, world.super_admin(), "BAG-1").status_code == 201
    # Saving a product under its own SKU is fine.
    url = f"{base}/products/{first.json()['id']}"
    assert world.client.patch(url, headers=admin, json={"sku": "bag-1"}).status_code == 200


def test_product_filters(world, admin, base):
    bags = world.client.post(f"{base}/categories", headers=admin, json={"name": "Bags"}).json()
    for fields in (
        {"name": "Tote", "category_id": bags["id"]},
        {"name": "Pen", "description": "Blue ink"},
    ):
        world.client.post(f"{base}/products", headers=admin, json=product(**fields))

    def names(**params):
        response = world.client.get(f"{base}/products", headers=admin, params=params)
        return [item["name"] for item in response.json()["items"]]

    assert names(category_id=bags["id"]) == ["Tote"]
    assert names(search="blue") == ["Pen"]
    assert names(status="inactive") == []


def test_categories(world, admin, base):
    url = f"{base}/categories"
    bags = world.client.post(url, headers=admin, json={"name": "Bags"}).json()
    assert world.client.post(url, headers=admin, json={"name": "bags"}).status_code == 409
    renamed = world.client.patch(f"{url}/{bags['id']}", headers=admin, json={"name": "BAGS"})
    assert renamed.json()["name"] == "BAGS"

    item = world.client.post(
        f"{base}/products", headers=admin, json=product(category_id=bags["id"])
    ).json()
    assert world.client.delete(f"{url}/{bags['id']}", headers=admin).status_code == 409
    world.client.patch(f"{base}/products/{item['id']}", headers=admin, json={"category_id": None})
    assert world.client.delete(f"{url}/{bags['id']}", headers=admin).status_code == 204
    assert world.client.get(url, headers=admin).json() == []
