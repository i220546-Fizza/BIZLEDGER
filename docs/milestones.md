# Milestones

## 1. Foundation: complete

- Monorepo, Git, environment settings, Docker Compose
- FastAPI under `/api/v1`, connected to PostgreSQL
- Alembic, with the `companies` table and both companies seeded by name
- Health check for the API, the database and pending migrations
- Dashboard, Companies and Settings pages, company switcher, responsive navigation
- Backend and frontend tests

Known limits: companies are read-only, the company switcher changes only what is
labelled on the dashboard because there are no records to filter, and pages for
later modules say that they are not built yet.

## Pending

2. Sign-in, companies, employees, roles and permissions, company isolation tests,
   audit log, rate limiting, editing company details and uploading logos
3. Customers and products
4. Tax rules, invoices, approval, credit notes, invoice PDF
5. Quotations and conversion to invoices
6. Payments, email, reports, live dashboard figures
7. Full security review, backups, deployment
