import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from argon2 import Type, extract_parameters
from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import AuthSession, PasswordToken, RateLimit
from app.services import email, passwords
from tests.factory import PASSWORD

LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
ME = "/api/v1/auth/me"
COOKIE = "bizledger_refresh"


@pytest.fixture
def mailbox(monkeypatch):
    sent = []
    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.example.com")
    monkeypatch.setattr(
        email, "send", lambda _s, to, subject, body: sent.append((to, subject, body)) or True
    )
    return sent


def token_from(text: str) -> str:
    return text.split("#token=")[1].split()[0]


def use_cookie(client, value):
    client.cookies.clear()
    client.cookies.set(COOKIE, value, path="/api/v1/auth")


def test_login_returns_token_and_protected_cookie(world):
    world.user("ali@example.com")

    response = world.client.post(LOGIN, json={"email": "ALI@Example.com", "password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "ali@example.com"
    cookie = response.headers["set-cookie"]
    for part in ("HttpOnly", "SameSite=strict", "Path=/api/v1/auth"):
        assert part in cookie
    assert response.headers["cache-control"] == "no-store"
    # The refresh token is only in the cookie, and only its hash is stored.
    secret = response.cookies[COOKIE].split(".")[1]
    assert secret not in response.text
    assert world.session.scalar(select(AuthSession.token_hash)) != secret


def test_cookie_is_secure_in_production(world, monkeypatch):
    world.user("ali@example.com")
    monkeypatch.setattr(get_settings(), "environment", "production")
    response = world.client.post(LOGIN, json={"email": "ali@example.com", "password": PASSWORD})
    assert "Secure" in response.headers["set-cookie"]


def test_every_failed_login_gets_the_same_answer(world):
    world.user("ali@example.com")
    world.user("off@example.com", is_active=False)
    world.user("invited@example.com", password_hash=None)

    answers = set()
    for address, password in [
        ("ali@example.com", "wrong"),
        ("nobody@example.com", PASSWORD),
        ("off@example.com", PASSWORD),
        ("invited@example.com", PASSWORD),
    ]:
        response = world.client.post(LOGIN, json={"email": address, "password": password})
        answers.add((response.status_code, response.json()["error"]["message"]))

    assert answers == {(401, "The email or password is not correct.")}


def test_validation_error_does_not_echo_the_password(world):
    response = world.client.post(LOGIN, json={"email": "bad", "password": "my-secret-password"})
    assert response.status_code == 422
    assert "my-secret-password" not in response.text


def test_login_is_rate_limited_and_the_limit_expires(world):
    world.user("ali@example.com")
    wrong = {"email": "ali@example.com", "password": "wrong"}
    assert {world.client.post(LOGIN, json=wrong).status_code for _ in range(10)} == {401}

    right = {"email": "ali@example.com", "password": PASSWORD}
    assert world.client.post(LOGIN, json=right).status_code == 429

    world.session.execute(update(RateLimit).values(expires_at=datetime.now(UTC)))
    world.session.commit()
    assert world.client.post(LOGIN, json=right).status_code == 200


def test_refresh_rotates_the_token(world):
    world.user("ali@example.com")
    world.sign_in("ali@example.com")
    first = world.client.cookies[COOKIE]

    response = world.client.post(REFRESH)

    assert response.status_code == 200
    assert response.cookies[COOKIE] != first
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert world.client.get(ME, headers=headers).status_code == 200


def test_two_tabs_can_refresh_together(world):
    world.user("ali@example.com")
    world.sign_in("ali@example.com")
    first = world.client.cookies[COOKIE]
    newest = world.client.post(REFRESH).cookies[COOKIE]

    use_cookie(world.client, first)
    second_tab = world.client.post(REFRESH)
    assert second_tab.status_code == 200
    assert "set-cookie" not in second_tab.headers

    use_cookie(world.client, newest)
    assert world.client.post(REFRESH).status_code == 200


def test_reusing_an_old_refresh_token_ends_the_session(world):
    world.user("ali@example.com")
    headers = world.sign_in("ali@example.com")
    stolen = world.client.cookies[COOKIE]
    newest = world.client.post(REFRESH).cookies[COOKIE]
    world.session.execute(
        update(AuthSession).values(rotated_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    world.session.commit()

    use_cookie(world.client, stolen)
    assert world.client.post(REFRESH).status_code == 401
    use_cookie(world.client, newest)
    assert world.client.post(REFRESH).status_code == 401
    assert world.client.get(ME, headers=headers).status_code == 401
    assert "session.token_reused" in world.actions()


@pytest.mark.parametrize("value", ["", "junk", "a.b", f"{uuid.uuid4()}.x"])
def test_bad_refresh_cookies_are_refused(world, value):
    use_cookie(world.client, value)
    assert world.client.post(REFRESH).status_code == 401


def test_logout_ends_the_session_at_once(world):
    world.user("ali@example.com")
    headers = world.sign_in("ali@example.com")
    cookie = world.client.cookies[COOKIE]

    assert world.client.post("/api/v1/auth/logout").status_code == 204

    assert COOKIE not in world.client.cookies
    assert world.client.get(ME, headers=headers).status_code == 401
    use_cookie(world.client, cookie)
    assert world.client.post(REFRESH).status_code == 401


def test_expired_session_is_refused(world):
    world.user("ali@example.com")
    headers = world.sign_in("ali@example.com")
    world.session.execute(update(AuthSession).values(expires_at=datetime.now(UTC)))
    world.session.commit()
    assert world.client.get(ME, headers=headers).status_code == 401
    assert world.client.post(REFRESH).status_code == 401


def test_forged_and_expired_access_tokens_are_refused(world):
    user = world.user("ali@example.com")
    world.sign_in("ali@example.com")
    now = datetime.now(UTC)
    claims = {
        "sub": str(user.id),
        "sid": str(world.session.scalar(select(AuthSession.id))),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    key = get_settings().jwt_secret.get_secret_value()

    def status(token):
        return world.client.get(ME, headers={"Authorization": f"Bearer {token}"}).status_code

    assert status(jwt.encode(claims, key, algorithm="HS256")) == 200
    assert status(jwt.encode(claims, "x" * 40, algorithm="HS256")) == 401
    assert status(jwt.encode(claims, None, algorithm="none")) == 401
    assert status(jwt.encode(claims | {"type": "other"}, key, algorithm="HS256")) == 401
    past = {"iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1)}
    assert status(jwt.encode(claims | past, key, algorithm="HS256")) == 401


def test_deactivated_account_is_signed_out_and_stays_out(world):
    user = world.user("ali@example.com")
    headers = world.sign_in("ali@example.com")
    owner = world.super_admin()
    url = f"/api/v1/users/{user.id}"

    assert world.client.patch(url, headers=owner, json={"is_active": False}).status_code == 200
    assert world.client.get(ME, headers=headers).status_code == 401
    # Turning the account on again must not bring the old session back.
    assert world.client.patch(url, headers=owner, json={"is_active": True}).status_code == 200
    assert world.client.get(ME, headers=headers).status_code == 401


def test_forgot_password_full_flow(world, mailbox):
    world.user("ali@example.com")
    old_session = world.sign_in("ali@example.com")

    known = world.client.post("/api/v1/auth/forgot-password", json={"email": "ali@example.com"})
    unknown = world.client.post("/api/v1/auth/forgot-password", json={"email": "no@example.com"})

    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [to for to, _, _ in mailbox] == ["ali@example.com"]
    token = token_from(mailbox[0][2])
    assert world.session.scalar(select(PasswordToken.token_hash)) != token

    new = {"token": token, "password": "a brand new password"}
    assert world.client.post("/api/v1/auth/set-password", json=new).status_code == 204
    assert world.client.get(ME, headers=old_session).status_code == 401
    world.sign_in("ali@example.com", "a brand new password")
    # The link works once.
    assert world.client.post("/api/v1/auth/set-password", json=new).status_code == 400


def test_forgot_password_says_when_email_is_off(world):
    response = world.client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "email_not_configured"


def test_forgot_password_is_rate_limited(world, mailbox):
    data = {"email": "ali@example.com"}
    codes = [
        world.client.post("/api/v1/auth/forgot-password", json=data).status_code for _ in range(6)
    ]
    assert codes == [202] * 5 + [429]


def test_expired_replaced_and_weak_password_links(world):
    user = world.user("ali@example.com", password_hash=None)
    first = token_from(passwords.create_link(world.session, get_settings(), user))
    second = token_from(passwords.create_link(world.session, get_settings(), user))
    world.session.commit()

    def status(token, password="a brand new password"):
        data = {"token": token, "password": password}
        return world.client.post("/api/v1/auth/set-password", json=data).status_code

    assert status(first) == 400
    assert status(second, "short") == 422
    assert status(second, "ALI@example.com") == 400
    # A refused password does not use up the link.
    assert status(second) == 204

    third = token_from(passwords.create_link(world.session, get_settings(), user))
    world.session.execute(update(PasswordToken).values(expires_at=datetime.now(UTC)))
    world.session.commit()
    assert status(third) == 400


def test_change_password_keeps_only_this_session(world):
    world.user("ali@example.com")
    other_device = world.sign_in("ali@example.com")
    this_device = world.sign_in("ali@example.com")
    url = "/api/v1/auth/change-password"

    wrong = {"current_password": "nope", "new_password": "a brand new password"}
    assert world.client.post(url, headers=this_device, json=wrong).status_code == 400
    right = {"current_password": PASSWORD, "new_password": "a brand new password"}
    assert world.client.post(url, headers=this_device, json=right).status_code == 204

    assert world.client.get(ME, headers=this_device).status_code == 200
    assert world.client.get(ME, headers=other_device).status_code == 401


def test_passwords_are_stored_with_argon2id_at_full_strength():
    parameters = extract_parameters(hash_password(PASSWORD))
    assert parameters.type is Type.ID
    # At least the OWASP minimum of 19 MiB and 2 passes.
    assert parameters.memory_cost >= 19 * 1024
    assert parameters.time_cost >= 2
