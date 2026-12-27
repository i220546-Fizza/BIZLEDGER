# BizLedger

Invoicing, quotations and business records for more than one company, starting
with Everfine Printers and Hashir Associates.

**Status: Milestone 1 (foundation) is complete.** Sign-in, customers, invoices
and the other modules are not built yet. See [docs/milestones.md](docs/milestones.md).

> There is no sign-in yet. Docker Compose therefore publishes every port on
> `127.0.0.1` only. Do not put this version on a network or the internet.

## Run it on Windows (PowerShell)

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), running.
Open PowerShell in the `BizLedger` folder.

**1. Create `.env` with a random database password (first time only)**

```powershell
(Get-Content .env.example) -replace '^POSTGRES_PASSWORD=.*', "POSTGRES_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content .env -Encoding ascii
```

Do not run this again later: PostgreSQL keeps the first password it was given.

**2. Start everything**

```powershell
docker compose up --build -d --wait
```

This starts PostgreSQL, applies the migrations, adds the two companies, and
starts the API and the web app.

**3. Open it**

```powershell
Start-Process http://127.0.0.1:5173
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

| Address | What it is |
| --- | --- |
| http://127.0.0.1:5173 | Web app |
| http://127.0.0.1:8000/api/docs | API documentation (hidden in production) |
| http://127.0.0.1:8000/api/v1/health | API, database and migration status |

**Stop it.** Your data is kept.

```powershell
docker compose down
```

`docker compose down -v` also deletes the database. Use it only when you want to
lose all data.

## Develop with live reload

This runs only PostgreSQL in Docker. You also need Python 3.13 (3.12 also works)
and Node.js 24 LTS (22.12 or later also works). Create `.env` first (step 1 above).

```powershell
docker compose stop frontend backend
docker compose up -d --wait db
```

Backend, in one PowerShell window:

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Frontend, in a second window:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

`npm.cmd` avoids the "running scripts is disabled" error that plain `npm` can
give in PowerShell.

## Test

The backend tests use real PostgreSQL. They drop and recreate a separate
`bizledger_test` database and never touch `bizledger`.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

```powershell
cd frontend
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `Set POSTGRES_PASSWORD in .env` | Do step 1. |
| `port is already allocated` | Change `POSTGRES_PORT`, `BACKEND_PORT` or `FRONTEND_PORT` in `.env`. |
| `password authentication failed` | `.env` no longer has the password the database was created with. Put it back. |
| Anything else | `docker compose ps`, then `docker compose logs backend migrate` |

## Layout

```
backend/    FastAPI application, Alembic migrations, tests
frontend/   React application
docs/       Architecture, milestones, invoice layout notes
storage/    Uploaded and generated files (not committed)
```

More detail: [docs/architecture.md](docs/architecture.md).
