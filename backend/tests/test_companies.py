import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api import deps
from app.core.config import Settings
from app.db.seed import seed_companies
from app.models import Company
from app.services import companies


def test_seed_creates_both_companies_without_inventing_details(session):
    assert seed_companies(session) == 2

    rows = session.scalars(select(Company).order_by(Company.name)).all()
    assert [c.name for c in rows] == ["Everfine Printers", "Hashir Associates"]
    for company in rows:
        for field in companies.PROFILE_FIELDS:
            assert getattr(company, field) is None
        assert company.created_at.utcoffset().total_seconds() == 0


def test_seed_never_overwrites_an_existing_company(session):
    seed_companies(session)
    company = session.scalars(select(Company).where(Company.slug == "everfine-printers")).one()
    company.name = "Renamed"
    session.commit()

    assert seed_companies(session) == 0
    session.refresh(company)
    assert company.name == "Renamed"


def test_slug_is_unique(session):
    session.add_all([Company(name="A", slug="same"), Company(name="B", slug="same")])
    with pytest.raises(IntegrityError):
        session.flush()


def test_list_returns_active_companies_and_missing_details(client, session):
    seed_companies(session)
    session.add(Company(name="Closed", slug="closed", is_active=False))
    everfine = session.scalars(select(Company).where(Company.slug == "everfine-printers")).one()
    everfine.phone = "test-value"
    session.commit()

    response = client.get("/api/v1/companies")

    assert response.status_code == 200
    first, second = response.json()
    assert first["name"] == "Everfine Printers"
    assert "Phone" not in first["missing_details"]
    assert "NTN" in first["missing_details"]
    assert second["name"] == "Hashir Associates"
    # Profile values themselves must not leave an endpoint that has no sign-in.
    assert "test-value" not in response.text


def test_list_is_closed_in_production(client, monkeypatch):
    production = Settings(environment="production", postgres_password="x")
    monkeypatch.setattr(deps, "get_settings", lambda: production)

    response = client.get("/api/v1/companies")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_database_failure_is_reported_without_internals(client, monkeypatch):
    def fail(_session):
        raise OperationalError("SELECT secret", {}, Exception("password=hunter2"))

    monkeypatch.setattr(companies, "list_companies", fail)

    response = client.get("/api/v1/companies")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "hunter2" not in response.text
