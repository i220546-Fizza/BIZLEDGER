"""Nobody reaches a company they do not belong to.

These tests read the list of routes from the API itself, so a route added later
is covered without anyone having to remember it here.
"""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.models import Category, Product

PUBLIC = {
    ("get", "/api/v1/health"),
    ("get", "/api/v1/health/live"),
    ("post", "/api/v1/auth/login"),
    ("post", "/api/v1/auth/refresh"),
    ("post", "/api/v1/auth/logout"),
    ("post", "/api/v1/auth/forgot-password"),
    ("post", "/api/v1/auth/set-password"),
}
ROUTES = [(method, path) for path, methods in app.openapi()["paths"].items() for method in methods]
COMPANY_ROUTES = [route for route in ROUTES if "{company_id}" in route[1]]


def fill(path: str, company_id) -> str:
    path = path.replace("{company_id}", str(company_id))
    for name in ("{employee_id}", "{user_id}", "{customer_id}", "{product_id}", "{category_id}"):
        path = path.replace(name, str(uuid.uuid4()))
    assert "{" not in path, "Teach fill() about the new path parameter"
    return path


def body_for(method: str, path: str) -> dict:
    """A valid body, so the request is refused for access and not for its content."""
    if path.endswith("/logo") and method == "put":
        return {"files": {"file": ("logo.png", b"x")}}
    product = {"kind": "product", "name": "X", "tax_category": "standard"}
    company = "/api/v1/companies/{company_id}"
    bodies = {
        ("post", f"{company}/customers"): {"name": "X"},
        ("patch", f"{company}/customers/{{customer_id}}"): {"name": "X"},
        ("post", f"{company}/products"): product,
        ("patch", f"{company}/products/{{product_id}}"): product,
        ("post", f"{company}/categories"): {"name": "X"},
        ("patch", f"{company}/categories/{{category_id}}"): {"name": "X"},
        ("post", "/api/v1/companies"): {"name": "New"},
        ("patch", "/api/v1/companies/{company_id}"): {"phone": "1"},
        ("put", "/api/v1/companies/{company_id}/status"): {"is_active": False},
        ("post", "/api/v1/companies/{company_id}/employees"): {
            "full_name": "X",
            "email": "x@example.com",
            "role_code": "viewer",
        },
        ("patch", "/api/v1/companies/{company_id}/employees/{employee_id}"): {"is_active": False},
        ("patch", "/api/v1/users/{user_id}"): {"is_active": False},
        ("post", "/api/v1/auth/change-password"): {
            "current_password": "x",
            "new_password": "long enough password",
        },
    }
    return {"json": bodies[(method, path)]} if (method, path) in bodies else {}


def test_there_are_company_routes_to_check():
    assert len(COMPANY_ROUTES) >= 22


@pytest.mark.parametrize(("method", "path"), sorted(set(ROUTES) - PUBLIC))
def test_every_route_needs_sign_in(world, method, path):
    url = fill(path, world.everfine.id)
    kwargs = body_for(method, path)

    assert world.client.request(method, url, **kwargs).status_code == 401
    bad = {"Authorization": "Bearer not.a.token"}
    assert world.client.request(method, url, headers=bad, **kwargs).status_code == 401


@pytest.mark.parametrize(("method", "path"), COMPANY_ROUTES)
def test_admin_of_one_company_cannot_touch_another(world, method, path):
    headers = world.person("admin@example.com", world.everfine, "company_admin")

    response = world.client.request(
        method, fill(path, world.hashir.id), headers=headers, **body_for(method, path)
    )

    # Company status is for super admins only and says so before looking anything up.
    expected = 403 if path.endswith("/status") else 404
    assert response.status_code == expected
    assert "Hashir" not in response.text
    world.session.refresh(world.hashir)
    assert world.hashir.is_active
    assert world.hashir.phone is None


@pytest.mark.parametrize(("method", "path"), COMPANY_ROUTES)
def test_deactivated_member_loses_access_at_once(world, method, path):
    user = world.user("leaver@example.com")
    member = world.member(world.everfine, user, "company_admin")
    headers = world.sign_in("leaver@example.com")
    member.is_active = False
    world.session.commit()

    response = world.client.request(
        method, fill(path, world.everfine.id), headers=headers, **body_for(method, path)
    )

    assert response.status_code == (403 if path.endswith("/status") else 404)


def test_lists_show_only_own_companies(world):
    headers = world.person("one@example.com", world.everfine, "viewer")

    companies = world.client.get("/api/v1/companies", headers=headers).json()

    assert [company["name"] for company in companies] == ["Everfine Printers"]


def test_unknown_and_foreign_companies_look_the_same(world):
    headers = world.person("one@example.com", world.everfine, "viewer")

    foreign = world.client.get(f"/api/v1/companies/{world.hashir.id}", headers=headers)
    unknown = world.client.get(f"/api/v1/companies/{uuid.uuid4()}", headers=headers)

    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_employee_id_from_another_company_is_not_found(world):
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    other = world.member(world.hashir, world.user("other@example.com"), "viewer")
    url = f"/api/v1/companies/{world.everfine.id}/employees/{other.id}"

    assert world.client.patch(url, headers=headers, json={"is_active": False}).status_code == 404
    assert world.client.post(f"{url}/password-link", headers=headers).status_code == 404
    world.session.refresh(other)
    assert other.is_active


def test_records_of_another_company_are_not_found(world):
    """Ids from Hashir, used in the URL of Everfine by an Everfine admin."""
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    owner = world.super_admin()
    theirs = f"/api/v1/companies/{world.hashir.id}"
    ours = f"/api/v1/companies/{world.everfine.id}"
    product = {"kind": "product", "name": "Theirs", "tax_category": "standard"}
    for path, body in (
        ("customers", {"name": "Theirs"}),
        ("products", product),
        ("categories", {"name": "Theirs"}),
    ):
        made = world.client.post(f"{theirs}/{path}", headers=owner, json=body)
        assert made.status_code == 201
        url = f"{ours}/{path}/{made.json()['id']}"
        change = {"name": "Changed"}
        assert world.client.patch(url, headers=headers, json=change).status_code == 404
        if path == "categories":
            assert world.client.delete(url, headers=headers).status_code == 404
            # Nor can it be attached to one of our own products.
            mixed = product | {"category_id": made.json()["id"]}
            response = world.client.post(f"{ours}/products", headers=headers, json=mixed)
            assert response.status_code == 404
        else:
            assert world.client.get(url, headers=headers).status_code == 404
        listed = world.client.get(f"{ours}/{path}", headers=headers, params={"search": "Theirs"})
        assert "Theirs" not in listed.text
        assert "Theirs" in world.client.get(f"{theirs}/{path}", headers=owner).text


def test_database_itself_refuses_a_category_from_another_company(world):
    category = Category(id=uuid.uuid4(), company_id=world.hashir.id, name="Theirs")
    world.session.add(category)
    world.session.commit()
    world.session.add(
        Product(
            company_id=world.everfine.id,
            category_id=category.id,
            kind="product",
            name="Ours",
            tax_category="standard",
        )
    )
    with pytest.raises(IntegrityError):
        world.session.flush()
    world.session.rollback()


def test_roles_are_separate_in_each_company(world):
    user = world.user("both@example.com")
    world.member(world.everfine, user, "company_admin")
    world.member(world.hashir, user, "viewer")
    headers = world.sign_in("both@example.com")

    def edit(company):
        url = f"/api/v1/companies/{company.id}"
        return world.client.patch(url, headers=headers, json={"phone": "1"}).status_code

    assert edit(world.everfine) == 200
    assert edit(world.hashir) == 403


def test_activity_stays_inside_its_company(world):
    everfine = world.person("a@example.com", world.everfine, "company_admin")
    hashir = world.person("b@example.com", world.hashir, "company_admin")
    world.client.patch(
        f"/api/v1/companies/{world.hashir.id}", headers=hashir, json={"phone": "hashir-secret"}
    )
    theirs = world.client.get(
        f"/api/v1/companies/{world.hashir.id}/audit-logs", headers=hashir
    ).json()["entries"]
    assert [entry["action"] for entry in theirs] == ["company.updated"]

    url = f"/api/v1/companies/{world.everfine.id}/audit-logs"
    assert world.client.get(url, headers=everfine).json()["entries"] == []
    # An entry id from the other company is not usable as a page marker either.
    marker = {"before": theirs[0]["id"]}
    assert world.client.get(url, headers=everfine, params=marker).status_code == 404


@pytest.mark.parametrize("role", ["company_admin", "manager", "accountant", "sales", "viewer"])
def test_system_routes_are_for_super_admins(world, role):
    headers = world.person("someone@example.com", world.everfine, role)

    assert world.client.get("/api/v1/users", headers=headers).status_code == 403
    assert world.client.get("/api/v1/audit-logs", headers=headers).status_code == 403
    created = world.client.post("/api/v1/companies", headers=headers, json={"name": "Mine"})
    assert created.status_code == 403


def test_inactive_company_is_closed_to_members_but_not_super_admins(world):
    member = world.person("admin@example.com", world.everfine, "company_admin")
    owner = world.super_admin()
    url = f"/api/v1/companies/{world.everfine.id}"

    closed = world.client.put(f"{url}/status", headers=owner, json={"is_active": False})
    assert closed.status_code == 200
    assert world.client.get(url, headers=member).status_code == 404
    assert world.client.get("/api/v1/companies", headers=member).json() == []
    assert world.client.get(url, headers=owner).status_code == 200
