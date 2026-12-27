# Architecture

## Overview

```
Browser -> web app (React) -> /api/v1 (FastAPI) -> PostgreSQL <- email worker -> mail server
```

The browser always calls `/api` on its own origin. Vite proxies it in
development and nginx does in Docker, so no CORS setup is needed. Mobile apps can
call the same `/api/v1` later.

## Backend

| Folder | Responsibility |
| --- | --- |
| `app/api/v1/endpoints` | HTTP only: parse the request, call a service, return a schema |
| `app/services` | Business rules and queries |
| `app/models` | SQLAlchemy tables |
| `app/schemas` | Pydantic request and response shapes |
| `app/documents` | PDF: `build` decides the content, `layout` draws it. `report` writes CSV and PDF |
| `app/core` | Settings and error handling |
| `app/db` | Engine, sessions, migrations helper, seed |

- Every error has the shape `{"error": {code, message, request_id}}`. The
  request id is also in the `X-Request-ID` header and the server log.
- Database access is synchronous. FastAPI runs these endpoints in a thread pool,
  and the email worker (`python -m app.worker`) uses the same services.
- Table changes go through Alembic. A test fails if a model changes without a
  migration. Create one with
  `.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "what changed"`
  and read it before applying it.
- Direct dependencies are in `pyproject.toml`; exact versions are pinned in
  `requirements*.txt`, generated with
  `uv pip compile pyproject.toml --universal --python-version 3.12 -o requirements.txt`
  and
  `uv pip compile pyproject.toml --group dev -c requirements.txt --universal --python-version 3.12 -o requirements-dev.txt`.

## Frontend

`src/features` holds code by business area, `src/components/ui` holds shadcn/ui
components, and `src/pages` puts them together. Every API response is checked
against a Zod schema before use. Design tokens are CSS variables in
`src/index.css`.

## Decisions and assumptions

| Decision | Reason |
| --- | --- |
| `companies` is the tenant table; business tables carry a required `company_id` | A new company is a new row, not a schema change |
| Company details are NULL until supplied | Nothing about the companies is invented |
| `ENVIRONMENT` defaults to production in code | A missing setting is strict instead of lax |
| Tax and identity numbers are checked for length only | Their exact formats have not been confirmed |
| Rate limits are counted in PostgreSQL | Shared by every API process without adding Redis yet |
| Logos are re-encoded as PNG in `storage/` | An upload can never be served as anything but an image |
| Database host port is 5433 | Avoids another PostgreSQL on 5432 |
| Background jobs use a PostgreSQL table and one small worker, not Redis and Celery | Email is the only job. This way an email is saved in the same transaction as its log, and there is no extra service to run and back up. Celery can call the same services if heavier jobs come |
| Customers and products are deactivated, never deleted | Invoices and quotations will refer to them |
| Money is `NUMERIC(14,2)` and travels as text in JSON | Floats cannot hold every amount exactly |
| A product has a tax category (standard, reduced, zero-rated, exempt), not a rate | Rates are set per company and date, never hardcoded |
| A blank default price means the price is agreed for each job | Common in printing |
| SKUs are optional, and unique within a company regardless of letter case | Not every company uses them |
| Invoices and quotations share columns, arithmetic and form parts, but have their own tables | Their steps differ, while the content of a document must behave the same in both |
| PDFs are drawn on request, not stored | The approved invoice holds copies of everything printed, so the content cannot change |
| `BUSINESS_TIMEZONE` (Asia/Karachi) decides what "today" is | Servers run in UTC, which would date late-evening documents wrongly |

Rules and their assumptions: [invoices](invoices.md), [quotations](quotations.md),
[payments](payments.md), [email](email.md) and [reports](reports.md). On a server:
[security](security.md), [backups](backups.md) and [deployment](deployment.md).
