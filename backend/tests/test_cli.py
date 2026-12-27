import pytest

from app import cli
from app.models import User
from tests.factory import PASSWORD


@pytest.fixture
def answers(monkeypatch):
    def give(inputs, secrets=()):
        inputs, secrets = iter(inputs), iter(secrets)
        monkeypatch.setattr("builtins.input", lambda _: next(inputs))
        monkeypatch.setattr("getpass.getpass", lambda _: next(secrets))

    return give


def test_super_admin_is_created_and_can_sign_in(world, answers):
    answers(["Owner@Example.com", "Owner"], [PASSWORD, PASSWORD])
    cli.create_super_admin(world.session)

    headers = world.sign_in("owner@example.com")
    assert len(world.client.get("/api/v1/companies", headers=headers).json()) == 2


@pytest.mark.parametrize("typed", [["short", "short"], [PASSWORD, "something else"]])
def test_super_admin_is_not_created_with_a_bad_password(world, answers, typed):
    answers(["owner@example.com", "Owner"], typed)
    with pytest.raises(SystemExit):
        cli.create_super_admin(world.session)
    assert world.session.query(User).count() == 0


def test_password_link_recovers_an_account(world, answers, capsys):
    world.user("owner@example.com", is_super_admin=True)
    answers(["owner@example.com"])
    cli.password_link(world.session)
    token = capsys.readouterr().out.strip().split("#token=")[1]

    data = {"token": token, "password": "a brand new password"}
    assert world.client.post("/api/v1/auth/set-password", json=data).status_code == 204
    world.sign_in("owner@example.com", "a brand new password")
