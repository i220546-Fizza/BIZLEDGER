"""Builds companies and people for a test."""

import uuid

from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Company, CompanyMember, User

PASSWORD = "correct horse battery"
# Cheap settings keep the many test sign-ins fast. Real hashing is tested in test_auth.
PASSWORD_HASH = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)


class World:
    def __init__(self, session: Session, client: TestClient) -> None:
        self.session = session
        self.client = client
        self.everfine = self.company("Everfine Printers")
        self.hashir = self.company("Hashir Associates")

    def company(self, name: str, **fields) -> Company:
        slug = name.lower().replace(" ", "-")
        return self._save(Company(id=uuid.uuid4(), name=name, slug=slug, **fields))

    def user(self, email: str, *, password_hash: str | None = PASSWORD_HASH, **fields) -> User:
        name = email.split("@")[0].title()
        return self._save(
            User(
                id=uuid.uuid4(), email=email, full_name=name, password_hash=password_hash, **fields
            )
        )

    def member(self, company: Company, user: User, role: str, **fields) -> CompanyMember:
        return self._save(
            CompanyMember(
                id=uuid.uuid4(), company_id=company.id, user_id=user.id, role_code=role, **fields
            )
        )

    def person(self, email: str, company: Company, role: str) -> dict[str, str]:
        """Create a user with a role and return their request headers."""
        self.member(company, self.user(email), role)
        return self.sign_in(email)

    def super_admin(self) -> dict[str, str]:
        self.user("owner@example.com", is_super_admin=True)
        return self.sign_in("owner@example.com")

    def sign_in(self, email: str, password: str = PASSWORD) -> dict[str, str]:
        response = self.client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def actions(self) -> list[str]:
        self.session.expire_all()
        return list(self.session.scalars(select(AuditLog.action).order_by(AuditLog.created_at)))

    def _save(self, row):
        self.session.add(row)
        self.session.commit()
        return row
