from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import User
from tests.factory import PASSWORD

REGISTER = "/api/v1/auth/register"
REGISTRATION = "/api/v1/auth/registration"
OWNER = {"email": "Owner@Example.com", "full_name": " Owner ", "password": PASSWORD}


def is_open(world) -> bool:
    return world.client.get(REGISTRATION).json()["open"]


def test_first_account_is_a_signed_in_super_admin_and_closes_registration(world):
    assert is_open(world)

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
    assert not is_open(world)
    world.sign_in("owner@example.com")


@pytest.mark.parametrize("fields", [{}, {"is_active": False}, {"password_hash": None}])
def test_any_existing_account_keeps_registration_closed(world, fields):
    world.user("ali@example.com", **fields)

    assert not is_open(world)
    response = world.client.post(REGISTER, json=OWNER)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "registration_closed"
    assert world.session.scalars(select(User.email)).all() == ["ali@example.com"]


def test_registration_is_never_open_in_production(world, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert not is_open(world)
    assert world.client.post(REGISTER, json=OWNER).status_code == 403
    assert world.session.query(User).count() == 0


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
    assert is_open(world)


def test_only_one_of_several_simultaneous_registrations_succeeds(world):
    def attempt(number):
        data = OWNER | {"email": f"owner{number}@example.com"}
        return world.client.post(REGISTER, json=data).status_code

    with ThreadPoolExecutor(5) as pool:
        statuses = sorted(pool.map(attempt, range(5)))

    assert statuses == [201, 403, 403, 403, 403]
    assert world.session.query(User).count() == 1
