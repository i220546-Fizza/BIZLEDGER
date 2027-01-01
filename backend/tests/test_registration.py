from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import User
from tests.factory import PASSWORD

REGISTER = "/api/v1/auth/register"
OPTIONS = "/api/v1/auth/options"
RESET = "/api/v1/auth/reset-with-code"
OWNER = {"email": "Owner@Example.com", "full_name": " Owner ", "password": PASSWORD}
SARA = {"email": "sara@example.com", "full_name": "Not Sara", "password": PASSWORD}
NEW_PASSWORD = "a brand new password"


def options(world) -> dict:
    return world.client.get(OPTIONS).json()


def reset(world, code, email="sara@example.com", password=NEW_PASSWORD):
    data = {"email": email, "recovery_code": code, "password": password}
    return world.client.post(RESET, json=data)


@pytest.fixture
def sara(world):
    """A registered account beside an existing owner. Returns the whole reply."""
    world.user("owner@example.com", is_super_admin=True)
    response = world.client.post(REGISTER, json=SARA)
    assert response.status_code == 201
    return response.json()


def test_first_account_owns_the_installation(world):
    assert options(world) == {
        "registration_open": True,
        "first_account": True,
        "email_reset": False,
    }

    response = world.client.post(REGISTER, json=OWNER)

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "owner@example.com"
    assert body["user"]["full_name"] == "Owner"
    assert body["user"]["is_super_admin"] is True
    assert "HttpOnly" in response.headers["set-cookie"]
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert len(world.client.get("/api/v1/companies", headers=headers).json()) == 2
    assert world.actions() == ["account.super_admin_registered", "login"]
    assert options(world)["first_account"] is False
    world.sign_in("owner@example.com")


@pytest.mark.parametrize("fields", [{}, {"is_active": False}, {"password_hash": None}])
def test_later_accounts_are_never_owners(world, fields):
    world.user("ali@example.com", **fields)
    response = world.client.post(REGISTER, json=SARA)
    assert response.status_code == 201
    assert response.json()["user"]["is_super_admin"] is False
    # What they can reach is checked route by route in test_isolation.


def test_an_email_is_registered_once(world, sara):
    again = SARA | {"email": "SARA@example.com", "password": NEW_PASSWORD}
    response = world.client.post(REGISTER, json=again)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "account_exists"
    world.sign_in("sara@example.com")


def test_production_needs_its_owner_before_anyone_registers(world, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert options(world)["registration_open"] is False
    assert world.client.post(REGISTER, json=OWNER).status_code == 403
    assert world.session.query(User).count() == 0

    world.user("owner@example.com", is_super_admin=True)
    assert options(world)["registration_open"] is True
    response = world.client.post(REGISTER, json=SARA)
    assert response.json()["user"]["is_super_admin"] is False


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"password": "short"}, 422),
        ({"email": "not an address"}, 422),
        ({"full_name": "  "}, 422),
        ({"is_super_admin": True}, 422),
        ({"password": "owner@example.com"}, 400),
    ],
)
def test_bad_details_create_nothing(world, change, status):
    assert world.client.post(REGISTER, json=OWNER | change).status_code == status
    assert world.session.query(User).count() == 0


def test_simultaneous_registrations_give_one_owner(world):
    def attempt(number):
        data = OWNER | {"email": f"owner{number}@example.com"}
        return world.client.post(REGISTER, json=data).status_code

    with ThreadPoolExecutor(5) as pool:
        assert list(pool.map(attempt, range(5))) == [201] * 5
    owners = world.session.scalars(select(User).where(User.is_super_admin)).all()
    assert len(owners) == 1


def test_recovery_code_resets_the_password_once(world, sara):
    old = {"Authorization": f"Bearer {sara['access_token']}"}
    code = sara["recovery_code"]
    assert code not in str(world.session.scalars(select(User.recovery_code_hash)).all())

    # A refused password does not use up the code, and typing it loosely is fine.
    assert reset(world, code, password="sara@example.com").status_code == 400
    response = reset(world, code.lower().replace("-", " "))

    assert response.status_code == 200
    assert world.client.get("/api/v1/auth/me", headers=old).status_code == 401
    world.sign_in("sara@example.com", NEW_PASSWORD)
    assert reset(world, code).status_code == 400
    assert reset(world, response.json()["recovery_code"], password=PASSWORD).status_code == 200


def test_every_failed_reset_gets_the_same_answer(world, sara):
    code = sara["recovery_code"]
    world.user("none@example.com")
    answers = {
        (r.status_code, r.json()["error"]["message"])
        for r in (
            reset(world, "AAAAA-AAAAA-AAAAA-AAAAA"),
            reset(world, "---"),
            reset(world, code, email="none@example.com"),
            reset(world, code, email="nobody@example.com"),
            reset(world, code, email="owner@example.com"),
        )
    }
    assert answers == {(400, "The email or recovery code is not correct.")}

    world.session.query(User).filter_by(email="sara@example.com").update({"is_active": False})
    world.session.commit()
    assert reset(world, code).status_code == 400


def test_resets_are_rate_limited(world, sara):
    codes = [reset(world, "wrong").status_code for _ in range(21)]
    assert codes == [400] * 20 + [429]


def test_two_requests_cannot_use_one_code(world, sara):
    with ThreadPoolExecutor(4) as pool:
        replies = list(pool.map(lambda _: reset(world, sara["recovery_code"]), range(4)))
    assert sorted(r.status_code for r in replies) == [200, 400, 400, 400]


def test_existing_account_gets_a_code_with_its_password(world):
    world.user("sara@example.com")
    headers = world.sign_in("sara@example.com")
    url = "/api/v1/auth/recovery-code"
    me = "/api/v1/auth/me"
    assert world.client.get(me, headers=headers).json()["has_recovery_code"] is False

    wrong = world.client.post(url, headers=headers, json={"current_password": "wrong"})
    assert wrong.status_code == 400
    first, second = (
        world.client.post(url, headers=headers, json={"current_password": PASSWORD}).json()
        for _ in range(2)
    )

    assert world.client.get(me, headers=headers).json()["has_recovery_code"] is True
    assert reset(world, first["recovery_code"]).status_code == 400
    assert reset(world, second["recovery_code"]).status_code == 200


def add(world, headers, **extra):
    data = {"full_name": "Sara", "email": "sara@example.com", "role_code": "viewer"} | extra
    return world.client.post(
        f"/api/v1/companies/{world.everfine.id}/employees", headers=headers, json=data
    )


def test_admin_confirms_who_registered_before_giving_access(world, sara):
    headers = world.sign_in("owner@example.com")
    stranger = {"Authorization": f"Bearer {sara['access_token']}"}

    refused = add(world, headers)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "registered_account"
    assert "Not Sara" in refused.json()["error"]["message"]
    assert world.client.get("/api/v1/companies", headers=stranger).json() == []

    assert add(world, headers, registered_account="keep").json()["password_link"] is None
    companies = world.client.get("/api/v1/companies", headers=stranger).json()
    assert [c["name"] for c in companies] == ["Everfine Printers"]


def test_replacing_a_registered_account_shuts_the_stranger_out(world, sara):
    headers = world.sign_in("owner@example.com")
    stranger = {"Authorization": f"Bearer {sara['access_token']}"}

    added = add(world, headers, registered_account="replace").json()

    assert added["employee"]["full_name"] == "Sara"
    assert world.client.get("/api/v1/auth/me", headers=stranger).status_code == 401
    assert reset(world, sara["recovery_code"]).status_code == 400
    token = added["password_link"]["link"].split("#token=")[1]
    data = {"token": token, "password": NEW_PASSWORD}
    assert world.client.post("/api/v1/auth/set-password", json=data).status_code == 204
    world.sign_in("sara@example.com", NEW_PASSWORD)


def test_replace_does_not_touch_someone_who_has_a_company(world):
    user = world.user("sara@example.com")
    world.member(world.hashir, user, "viewer")
    admin = world.person("admin@example.com", world.everfine, "company_admin")
    assert add(world, admin, registered_account="replace").json()["password_link"] is None
    world.sign_in("sara@example.com")
