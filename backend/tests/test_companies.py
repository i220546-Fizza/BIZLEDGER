import io

import pytest
from PIL import Image
from sqlalchemy import select

from app.core.permissions import Perm
from app.db.seed import seed_companies
from app.models import AuditLog, Company, Permission
from app.services.companies import EXPECTED_DETAILS


def image(kind="PNG", size=(40, 20)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "teal").save(buffer, format=kind)
    return buffer.getvalue()


def test_seed_creates_both_companies_without_inventing_details(session):
    assert seed_companies(session) == 2
    assert seed_companies(session) == 0

    rows = session.scalars(select(Company).order_by(Company.name)).all()
    assert [c.name for c in rows] == ["Everfine Printers", "Hashir Associates"]
    for company in rows:
        assert all(getattr(company, field) is None for field in [*EXPECTED_DETAILS, "cnic"])


def test_permissions_in_code_match_the_database(session):
    assert set(session.scalars(select(Permission.code))) == set(Perm)


@pytest.mark.parametrize(
    ("role", "can_edit", "sees_employees", "manages_employees", "sees_activity"),
    [
        ("company_admin", True, True, True, True),
        ("manager", False, True, False, False),
        ("accountant", False, False, False, False),
        ("sales", False, False, False, False),
        ("viewer", False, False, False, False),
    ],
)
def test_what_each_role_can_do(
    world, role, can_edit, sees_employees, manages_employees, sees_activity
):
    headers = world.person("someone@example.com", world.everfine, role)
    url = f"/api/v1/companies/{world.everfine.id}"
    new = {"full_name": "New", "email": "new@example.com", "role_code": "viewer"}

    def allowed(response):
        assert response.status_code in (200, 201, 403)
        return response.status_code != 403

    assert allowed(world.client.get(url, headers=headers))
    assert allowed(world.client.patch(url, headers=headers, json={"phone": "1"})) == can_edit
    logo = {"file": ("logo.png", image())}
    assert allowed(world.client.put(f"{url}/logo", headers=headers, files=logo)) == can_edit
    assert allowed(world.client.get(f"{url}/employees", headers=headers)) == sees_employees
    assert (
        allowed(world.client.post(f"{url}/employees", headers=headers, json=new))
        == manages_employees
    )
    assert allowed(world.client.get(f"{url}/audit-logs", headers=headers)) == sees_activity


def test_update_changes_only_sent_fields_and_is_audited(world):
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    url = f"/api/v1/companies/{world.everfine.id}"
    world.client.patch(url, headers=headers, json={"phone": "111", "ntn": " 222 "})

    response = world.client.patch(url, headers=headers, json={"phone": "  "})

    assert response.status_code == 200
    assert response.json()["phone"] is None
    assert response.json()["ntn"] == "222"
    entry = world.session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc())).first()
    assert entry.details == {"phone": {"from": "111", "to": None}}
    assert entry.company_id == world.everfine.id


@pytest.mark.parametrize(
    "data",
    [
        {"name": ""},
        {"name": None},
        {"email": "not-an-email"},
        {"phone": "1" * 51},
        {"address": "bad\u0000byte"},
        {"slug": "x"},
        {"is_active": False},
    ],
)
def test_invalid_company_details_are_refused(world, data):
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    url = f"/api/v1/companies/{world.everfine.id}"
    assert world.client.patch(url, headers=headers, json=data).status_code == 422


def test_super_admin_can_add_a_third_company(world):
    headers = world.super_admin()

    created = world.client.post("/api/v1/companies", headers=headers, json={"name": "Third Co."})
    again = world.client.post("/api/v1/companies", headers=headers, json={"name": "Third Co."})

    assert created.status_code == 201
    assert created.json()["slug"] == "third-co"
    assert again.status_code == 409
    listed = world.client.get("/api/v1/companies", headers=headers).json()
    assert len(listed) == 3
    assert {company["role"] for company in listed} == {"Super Admin"}


def test_logo_upload_replace_and_remove(world, storage):
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    url = f"/api/v1/companies/{world.everfine.id}/logo"

    first = world.client.put(url, headers=headers, files={"file": ("a.png", image())})
    second = world.client.put(url, headers=headers, files={"file": ("b.jpg", image("JPEG"))})

    assert first.status_code == second.status_code == 200
    assert first.json()["logo_version"] != second.json()["logo_version"]
    assert len(list(storage.rglob("*.png"))) == 1
    served = world.client.get(url, headers=headers)
    assert served.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(served.content)).size == (40, 20)

    assert world.client.delete(url, headers=headers).json()["logo_version"] is None
    assert world.client.get(url, headers=headers).status_code == 404
    assert list(storage.rglob("*.png")) == []


def test_logo_drops_anything_hidden_in_the_file(world):
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    url = f"/api/v1/companies/{world.everfine.id}/logo"
    upload = image() + b"<script>alert(1)</script>"
    world.client.put(url, headers=headers, files={"file": ("../../evil.png", upload)})
    assert b"<script>" not in world.client.get(url, headers=headers).content


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (b"", 400),
        (b"not an image", 400),
        (b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>", 400),
        (image("GIF"), 400),
        (image()[:60], 400),
        (b"0" * (2 * 1024 * 1024 + 1), 413),
        (image(size=(6000, 5000)), 400),
    ],
    ids=["empty", "text", "svg", "gif", "truncated", "too-big", "too-many-pixels"],
)
def test_bad_logos_are_refused(world, storage, content, status):
    headers = world.person("admin@example.com", world.everfine, "company_admin")
    url = f"/api/v1/companies/{world.everfine.id}/logo"
    # The name and type claim a PNG; only the content counts.
    files = {"file": ("logo.png", content, "image/png")}
    assert world.client.put(url, headers=headers, files=files).status_code == status
    assert list(storage.rglob("*.png")) == []


def test_company_name_is_one_line(world):
    """The name goes into email subjects, where a line break is not possible."""
    company = world.company("Test Company")
    headers = world.super_admin()
    response = world.client.patch(
        f"/api/v1/companies/{company.id}", json={"name": "A\nB"}, headers=headers
    )
    assert response.status_code == 422
