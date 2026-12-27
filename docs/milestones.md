# Milestones

## 1. Foundation: complete

- Monorepo, Git, environment settings, Docker Compose
- FastAPI under `/api/v1`, connected to PostgreSQL
- Alembic, with the `companies` table and both companies seeded by name
- Health check for the API, the database and pending migrations
- Dashboard, Companies and Settings pages, company switcher, responsive navigation
- Backend and frontend tests

## 2. Sign-in, companies and permissions: complete

- Sign-in, sign-out, password change, one-time password links, optional email
- Six roles, checked on the server for the company in each request
- Company profile editing, logo upload, adding and deactivating companies
- Adding employees, changing roles, deactivating access or whole accounts
- Activity log that cannot be edited
- Limits on repeated sign-in and password attempts
- Tests that try every company route as an outsider

Known limits:

- Manager, Accountant, Sales Employee and Viewer differ little so far, because
  the records they work with do not exist yet.
- Names and email addresses of people cannot be edited yet.
- The company switcher has no business records to filter on the dashboard.

## Pending

3. Customers and products
4. Tax rules, invoices, approval, credit notes, invoice PDF
5. Quotations and conversion to invoices
6. Payments, company email, reports, live dashboard figures
7. Full security review, HTTPS, backups, deployment
