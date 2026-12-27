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

- Names and email addresses of people cannot be edited yet.

## 3. Customers and products: complete

- Customers with addresses, tax numbers and notes: add, edit, deactivate, search
- Products and services with categories, units, default prices and tax categories
- Permissions for both, activity entries, and paging on every list

Known limits:

- A customer's payments and ledger appear with Milestone 6.
- There is no import from Excel or CSV.

## 4. Invoices and PDFs: complete

- Sales tax rates by company, category and start date, with none built in
- Sales tax and non-tax invoices, prices with or without tax, discounts per line
- Draft, approval, sent, overdue and cancelled, with history on each invoice
- Numbering per company and document type, given at approval
- Approved invoices locked by the application and by the database
- Credit notes for part or all of an invoice, and corrections
- PDF in the layout of the Everfine invoice, adjustable for each company
- Dashboard figures from approved invoices

Known limits:

- "Mark as sent" records that you sent an invoice. BizLedger emails it from Milestone 6.
- Partially paid and Paid appear with payments in Milestone 6.
- The PDF font covers Latin, Greek and Cyrillic letters. Urdu text does not print yet.

## 5. Quotations: complete

- Quotations with items, discounts, tax, terms, notes and a valid-until date
- Draft, sent, accepted, rejected, expired and converted, with history
- Own numbering, default terms and validity for each company
- PDF to view, print and download
- One-time conversion into an invoice draft that keeps the quotation's number
- Quotations on the customer page and counts on the dashboard

Known limits:

- Emailing a quotation comes with company email in Milestone 6. Until then,
  download the PDF and send it yourself.
- The conversion rate report comes with the other reports in Milestone 6.

## Pending

6. Payments, company email, reports, payment figures on the dashboard
7. Full security review, HTTPS, backups, deployment
