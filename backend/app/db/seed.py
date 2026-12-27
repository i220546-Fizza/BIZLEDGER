"""Create the two initial companies. Run with: python -m app.db.seed

Safe to run again: a company that already exists is never changed. Only the
names are known, so every other detail is left blank rather than invented.
"""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models import Company

INITIAL_COMPANIES = [
    {"name": "Everfine Printers", "slug": "everfine-printers"},
    {"name": "Hashir Associates", "slug": "hashir-associates"},
]


def seed_companies(session: Session) -> int:
    """Insert missing companies and return how many were created."""
    created = session.scalars(
        insert(Company).on_conflict_do_nothing(index_elements=[Company.slug]).returning(Company.id),
        INITIAL_COMPANIES,
    ).all()
    session.commit()
    return len(created)


if __name__ == "__main__":
    with Session(get_engine()) as db:
        print(f"Companies created: {seed_companies(db)}")
