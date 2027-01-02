# BizLedger

Invoicing, quotations and business records for more than one company, starting
with Everfine Printers and Hashir Associates.

**Status: all seven milestones are complete:** sign-in, company profiles, employees
and permissions, customers, products, cash memos with approval, credit notes and
PDFs, quotations that become cash memos, payments with receipts, emailing documents
to customers, reports, daily backups, and the files to run it on a server with HTTPS.
Nothing is deployed yet. What differs from the original brief is in
[docs/brief-check.md](docs/brief-check.md).

> Docker Compose opens BizLedger on this computer only (`127.0.0.1`). Putting it
> on the internet needs HTTPS. Follow [docs/deployment.md](docs/deployment.md) for that.

## Open it on Windows without commands

Double-click **Open BizLedger** in this folder. It starts Docker Desktop if needed,
starts BizLedger and opens it in the browser. The first time, it also puts a
**BizLedger** icon on your desktop, and from then on that icon is all you need.

To get a new version, double-click **Update BizLedger**. Your data is kept.

To open only the link, http://127.0.0.1:5173, turn on **Settings, General, Start Docker
Desktop when you sign in to your computer** in Docker Desktop. BizLedger then starts
with the computer, a minute or two after you sign in, unless you stopped it with
`docker compose down`. The link works only on this computer.

A new computer first needs Docker Desktop and step 1 below.

## Run it on Windows (PowerShell)

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), running.
Open PowerShell in the `BizLedger` folder.

**1. Create `.env` with random secrets (first time only)**

```powershell
$id = { [guid]::NewGuid().ToString('N') }
(Get-Content .env.example) -replace '^POSTGRES_PASSWORD=.*', "POSTGRES_PASSWORD=$(& $id)" -replace '^JWT_SECRET=.*', "JWT_SECRET=$(& $id)$(& $id)" -replace '^ENCRYPTION_KEY=.*', "ENCRYPTION_KEY=$(& $id)$(& $id)" | Set-Content .env -Encoding ascii
```

Do not run this again later: PostgreSQL keeps the first password it was given.
If you already ran an earlier milestone, follow [Upgrade](#upgrade-from-an-earlier-milestone) instead.

**2. Start everything**

```powershell
docker compose up --build -d --wait
```

This starts PostgreSQL, applies the migrations, adds the two companies, and
starts the API, the web app, the worker that sends email and the daily backup.

**3. Create your account (first time only)**

```powershell
Start-Process http://127.0.0.1:5173/register
```

Enter your name, email and a password. This first account is the super admin: it can
open every company. Write down the recovery code that appears, because it resets a
forgotten password. People who register later see no company until you give them access.

**4. Next time, open it and sign in**

```powershell
Start-Process http://127.0.0.1:5173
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

## Upgrade from an earlier milestone

Run this in the folder that contains the old `BizLedger` folder and the new zip.
It keeps your database, settings and logos.

```powershell
cd BizLedger
docker compose down
cd ..
Rename-Item BizLedger BizLedger-old
Expand-Archive .\BizLedger-milestone-7.zip -DestinationPath .
Copy-Item BizLedger-old\.env BizLedger\.env
Copy-Item BizLedger-old\storage\* BizLedger\storage -Recurse -Force
if (Test-Path BizLedger-old\backups) { Copy-Item BizLedger-old\backups\* BizLedger\backups -Force }
cd BizLedger
foreach ($name in 'JWT_SECRET', 'ENCRYPTION_KEY') {
  if (-not (Select-String -Path .env -Pattern "^$name=." -Quiet)) { Add-Content .env "$name=$([guid]::NewGuid().ToString('N'))$([guid]::NewGuid().ToString('N'))" -Encoding ascii }
}
docker compose up --build -d --wait
```

If you come from Milestone 1, continue with step 3 above to create your account.
Delete `BizLedger-old` once everything works.

## Before your first cash memo or quotation

Choose a company at the top, then:

1. **Companies**, the company's name: add the address, phone, email, NTN, STRN,
   bank details and logo. They are printed on cash memos and quotations. A sales tax cash memo
   cannot be approved without the NTN and STRN.
2. **Settings, Sales tax rates:** add each rate with the date it starts. BizLedger
   comes with no rates on purpose. Check them with your tax adviser.
3. **Settings, Document numbers:** to continue from your paper cash memos, set the
   next number (and an empty prefix, if you use none).
4. **Settings, Document design:** set the colour, side strip, note and payment
   terms, and the usual terms and validity of your quotations.

A cash memo is a draft until someone approves it. Approval gives it its number and
locks it. How that works is in [docs/invoices.md](docs/invoices.md).

A quotation gets its number when you issue it. Record the customer's answer, and
convert an accepted quotation into a cash memo draft with one button. See
[docs/quotations.md](docs/quotations.md).

## Payments, email and reports

- **Record payment** on a cash memo, a customer or the Payments page. One payment can
  settle several cash memos, and what is left over stays on the customer's account.
  See [docs/payments.md](docs/payments.md).
- **View PDF, Print and Download** on A4 or A5. Choose the paper size next to them.
- **Email to customer** on an approved cash memo, an issued quotation or a payment
  attaches the PDF. First choose the company and fill in **Settings, Email** with
  the details from your email provider, then use "Send a test to my address".
  Each company has its own mailbox. See [docs/email.md](docs/email.md).
- **Reports** shows sales, tax, receivables, payments and quotation figures for the
  dates you choose, and saves them as CSV or PDF. See [docs/reports.md](docs/reports.md).

## Backups

BizLedger saves its data once a day in the `backups` folder. **Copy that folder and
`.env` to another place regularly,** because a backup on the same disk is lost with it.
To make one now:

```powershell
docker compose exec backup sh /backup.sh now
```

How to restore one is in [docs/backups.md](docs/backups.md).

## People and passwords

- **Add an employee:** choose a company at the top, then Employees, Add employee.
  Email is off at first, so the app shows a one-time link for you to pass on. The
  employee uses it to set their own password. Until BizLedger is on a server, the
  link, like the app, opens only on the computer that runs it.
- **Someone registers themselves:** they can sign in but see no company and no records.
  To give access, add them as an employee with the same email. BizLedger asks you to
  confirm that it was really them, because registering does not prove whose email it is.
- **Forgotten password:** use "Forgot your password?" with your recovery code. You get the
  code when you register. Create or replace it on Your account, in the menu at the top right.
  Without a code, an administrator opens Employees, Manage, Create password link.
- **The super admin lost both the password and the code:** run
  `docker compose exec backend python -m app.cli password-link`.
- **Turn password emails on:** fill in the `SMTP_` lines in `.env`, then run
  `docker compose up -d --wait`. This mailbox is only for password links. Customers
  get email from each company's own mailbox in Settings.

What each role can do is in [docs/access-control.md](docs/access-control.md).

## Develop with live reload

This runs only PostgreSQL in Docker. You also need Python 3.13 (3.12 also works)
and Node.js 24 LTS (22.12 or later also works). Create `.env` first (step 1 above).

```powershell
docker compose stop frontend backend worker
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

Email worker, in a third window. Without it, emails to customers stay waiting:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.worker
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
| `Set POSTGRES_PASSWORD in .env` or `Set JWT_SECRET in .env` | Do step 1, or the upgrade steps if you already have a `.env`. |
| `port is already allocated` | Change `POSTGRES_PORT`, `BACKEND_PORT` or `FRONTEND_PORT` in `.env`. |
| `password authentication failed` | `.env` no longer has the password the database was created with. Put it back. |
| An email stays "Waiting" | `docker compose ps` should list `worker`. Then `docker compose logs worker`. |
| `The server has no ENCRYPTION_KEY yet` | Do the `foreach` lines of the upgrade steps, then `docker compose up -d --wait`. |
| `backup` is `unhealthy` | The daily backup is missing. `docker compose logs backup` says why. |
| Anything else | `docker compose ps`, then `docker compose logs backend migrate` |

## Layout

```
backend/    FastAPI application, Alembic migrations, tests
frontend/   React application
docs/       Architecture, access control, milestones, and how each part works
deploy/     Backup script, HTTPS proxy settings
windows/    What "Open BizLedger" and "Update BizLedger" run
storage/    Uploaded logos (not committed)
backups/    Daily backups (not committed)
```

More detail: [architecture](docs/architecture.md), [access control](docs/access-control.md),
[cash memos](docs/invoices.md), [quotations](docs/quotations.md), [payments](docs/payments.md),
[email](docs/email.md), [reports](docs/reports.md), [security](docs/security.md),
[backups](docs/backups.md) and [deployment](docs/deployment.md).
