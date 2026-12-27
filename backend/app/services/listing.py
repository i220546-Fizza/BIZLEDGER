"""Search and paging shared by the record lists."""

from typing import Literal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session

PAGE_SIZE = 25
MAX_WORDS = 10
Status = Literal["active", "inactive", "all"]


def filter_status[S: Select](query: S, column: InstrumentedAttribute, status: Status) -> S:
    return query if status == "all" else query.where(column.is_(status == "active"))


def filter_words[S: Select](query: S, search: str, *columns: InstrumentedAttribute) -> S:
    """Keep rows where every word appears in some column, in any letter case."""
    for word in search.split()[:MAX_WORDS]:
        # autoescape makes '%' and '_' ordinary characters.
        query = query.where(or_(*(column.icontains(word, autoescape=True) for column in columns)))
    return query


def fetch_page[T](session: Session, query: Select[tuple[T]], number: int) -> tuple[list[T], int]:
    """Return one page of rows and the number of rows on all pages."""
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = session.scalars(query.limit(PAGE_SIZE).offset((number - 1) * PAGE_SIZE)).all()
    return list(rows), total or 0
