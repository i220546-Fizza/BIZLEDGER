import pytest
from sqlalchemy import Text, func, select, text
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings
from app.models import AuditLog, User
from app.services import email
from tests.factory import PASSWORD


@pytest.fixture
def admin(world):
    return world.person("admin@example.com", world.everfine, "company_admin")


def employees_url(company) -> str:
    return f"/api/v1/companies/{company.id}/employees"


def new_employee(address="sara@example.com", role="sales") -> dict:
    return {"full_name": "Sara", "email": address, "role_code": role}


def test_invited_employee_sets_a_password_and_signs_in(world, admin):
    created = world.client.post(employees_url(world.everfine), headers=admin, json=new_employee())

    assert created.status_code == 201
    body = created.json()
    assert body["employee"]["account_status"] == "invited"
    assert body["password_link"]["emailed"] is False
    link = body["password_link"]["link"]
    assert link.startswith(f"{get_settings().public_url}/set-password#token=")

    token = link.split("#token=")[1]
    data = {"token": token, "password": PASSWORD}
    assert world.client.post("/api/v1/auth/set-password", json=data).status_code == 204
    sara = world.sign_in("sara@example.com")
    companies = world.client.get("/api/v1/companies", headers=sara).json()
    assert [(c["name"], c["role"]) for c in companies] == [("Everfine Printers", "Sales Employee")]
    # The link never reaches the activity log.
    logged = world.session.scalar(select(func.string_agg(AuditLog.details.cast(Text), "")))
    assert token not in logged


def test_link_is_emailed_when_email_is_on(world, admin, monkeypatch):
    sent = []
    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.example.com")
    monkeypatch.setattr(email, "send", lambda _s, to, _t, body: sent.append((to, body)) or True)

    created = world.client.post(employees_url(world.everfine), headers=admin, json=new_employee())

    # The administrator does not see a link that went to the employee.
    assert created.json()["password_link"] == {"emailed": True, "link": None}
    assert sent[0][0] == "sara@example.com"
    assert "#token=" in sent[0][1]


def test_link_is_shown_when_the_email_fails(world, admin, monkeypatch):
    # A real attempt, against a port where nothing listens.
    monkeypatch.setattr(get_settings(), "smtp_host", "127.0.0.1")
    monkeypatch.setattr(get_settings(), "smtp_port", 1)
    created = world.client.post(employees_url(world.everfine), headers=admin, json=new_employee())
    assert created.status_code == 201
    assert created.json()["password_link"]["emailed"] is False
    assert created.json()["password_link"]["link"]


def test_existing_person_can_join_a_second_company(world, admin):
    world.member(world.hashir, world.user("sara@example.com"), "manager")

    created = world.client.post(employees_url(world.everfine), headers=admin, json=new_employee())
    again = world.client.post(employees_url(world.everfine), headers=admin, json=new_employee())

    assert created.status_code == 201
    assert created.json()["password_link"] is None
    assert again.status_code == 409
    assert world.session.scalar(select(func.count()).select_from(User)) == 2
    sara = world.sign_in("sara@example.com")
    roles = {
        c["name"]: c["role"] for c in world.client.get("/api/v1/companies", headers=sara).json()
    }
    assert roles == {"Everfine Printers": "Sales Employee", "Hashir Associates": "Manager"}


def test_admin_cannot_take_over_someone_who_works_elsewhere(world, admin):
    sara = world.user("sara@example.com")
    world.member(world.hashir, sara, "company_admin")
    member = world.member(world.everfine, sara, "viewer")
    url = f"{employees_url(world.everfine)}/{member.id}/password-link"

    refused = world.client.post(url, headers=admin)
    assert refused.status_code == 403
    assert "token" not in refused.text

    assert world.client.post(url, headers=world.super_admin()).status_code == 200


def test_admin_cannot_get_a_link_for_a_super_admin(world, admin):
    owner = world.user("owner@example.com", is_super_admin=True)
    member = world.member(world.everfine, owner, "viewer")
    url = f"{employees_url(world.everfine)}/{member.id}/password-link"
    assert world.client.post(url, headers=admin).status_code == 403


def test_invited_person_cannot_be_added_elsewhere_before_first_sign_in(world, admin):
    """Whoever invited them may still hold the link that sets their password."""
    world.member(world.hashir, world.user("sara@example.com", password_hash=None), "viewer")
    response = world.client.post(employees_url(world.everfine), headers=admin, json=new_employee())
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "account_not_ready"


def test_role_change_and_deactivation_apply_at_once(world, admin):
    member = world.member(world.everfine, world.user("sara@example.com"), "viewer")
    sara = world.sign_in("sara@example.com")
    url = f"{employees_url(world.everfine)}/{member.id}"

    assert world.client.get(employees_url(world.everfine), headers=sara).status_code == 403
    changed = world.client.patch(url, headers=admin, json={"role_code": "manager"})
    assert changed.json()["role_name"] == "Manager"
    assert world.client.get(employees_url(world.everfine), headers=sara).status_code == 200
    world.client.patch(url, headers=admin, json={"is_active": False})
    assert world.client.get(employees_url(world.everfine), headers=sara).status_code == 404

    assert world.actions()[-2:] == ["employee.role_changed", "employee.deactivated"]


def test_nobody_changes_their_own_access(world, admin):
    listed = world.client.get(employees_url(world.everfine), headers=admin).json()
    url = f"{employees_url(world.everfine)}/{listed[0]['id']}"
    for change in ({"role_code": "viewer"}, {"is_active": False}):
        assert world.client.patch(url, headers=admin, json=change).status_code == 409

    owner = world.super_admin()
    me = world.client.get("/api/v1/auth/me", headers=owner).json()
    off = world.client.patch(f"/api/v1/users/{me['id']}", headers=owner, json={"is_active": False})
    assert off.status_code == 409


def test_unknown_roles_and_super_admin_cannot_be_assigned(world, admin):
    for role in ("super_admin", "owner", ""):
        data = new_employee(role=role)
        response = world.client.post(employees_url(world.everfine), headers=admin, json=data)
        assert response.status_code == 400
    extra = new_employee() | {"is_super_admin": True}
    response = world.client.post(employees_url(world.everfine), headers=admin, json=extra)
    assert response.status_code == 422
    assert world.session.scalar(select(func.count()).select_from(User)) == 1


def test_activity_is_paged_newest_first(world, admin):
    company = f"/api/v1/companies/{world.everfine.id}"
    for number in range(55):
        world.client.patch(company, headers=admin, json={"phone": str(number)})

    first = world.client.get(f"{company}/audit-logs", headers=admin).json()
    rest = world.client.get(
        f"{company}/audit-logs", headers=admin, params={"before": first["next_before"]}
    ).json()

    assert (len(first["entries"]), len(rest["entries"])) == (50, 5)
    assert first["entries"][0]["details"]["phone"]["to"] == "54"
    assert first["entries"][0]["actor_name"] == "Admin"
    assert rest["next_before"] is None


@pytest.mark.parametrize("statement", ["DELETE FROM audit_logs", "UPDATE audit_logs SET action=''"])
def test_activity_cannot_be_changed(world, admin, statement):
    with pytest.raises(DBAPIError, match="append-only"):
        world.session.execute(text(statement))
    world.session.rollback()
