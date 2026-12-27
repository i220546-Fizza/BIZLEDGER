# Architecture

## Overview

```
Browser -> web app (React) -> /api/v1 (FastAPI) -> PostgreSQL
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
| `app/core` | Settings and error handling |
| `app/db` | Engine, sessions, migrations helper, seed |

- Every error has the shape `{"error": {code, message, request_id}}`. The
  request id is also in the `X-Request-ID` header and the server log.
- Database access is synchronous. FastAPI runs these endpoints in a thread pool,
  and the same services can later run in Celery workers and PDF jobs.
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
| `companies` is the tenant table; business tables will carry a required `company_id` | A new company is a new row, not a schema change |
| Company details are NULL until supplied | Nothing about the companies is invented |
| Dashboard figures are blank, not zero | No invoice or payment tables exist, so a zero would be a made-up figure |
| `ENVIRONMENT` defaults to production in code | A missing setting closes the API instead of opening it |
| `/companies` returns names and which details are blank, never their values, and answers 401 in production | There is no sign-in until Milestone 2 |
| Database host port is 5433 | Avoids another PostgreSQL on 5432 |
| Redis, Celery, JWT, Argon2, React Hook Form and ReportLab are not installed yet | Each is added by the milestone that first uses it |
