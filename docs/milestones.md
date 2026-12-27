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

- The PDF font covers Latin, Greek and Cyrillic letters. Urdu text does not print yet.

## 5. Quotations: complete

- Quotations with items, discounts, tax, terms, notes and a valid-until date
- Draft, sent, accepted, rejected, expired and converted, with history
- Own numbering, default terms and validity for each company
- PDF to view, print and download
- One-time conversion into an invoice draft that keeps the quotation's number
- Quotations on the customer page and counts on the dashboard

## 6. Payments, email and reports: complete

- Full and partial payments, one payment for several invoices, money on account
- Protection against applying too much and against recording a payment twice
- Payment receipt PDF, voiding with a reason, history on each payment
- Customer balance and ledger
- A mailbox for each company, with its password encrypted
- Emailing invoices, quotations and receipts with the PDF, a delivery log and retries
- Eleven reports for each company and one that compares companies, as CSV or PDF
- Recent payments on the dashboard

Known limits:

- Email was tested against a test mail server only, not with a real provider.
- BizLedger knows whether the mail server accepted an email, not whether it was read
  or bounced later.
- Refunds are not recorded. A payment can be voided or left on account.
- The report PDF has the same letters as the invoice PDF, so Urdu does not print yet.

## 7. Testing, security and deployment: complete

- Security review of the whole application, with its findings fixed: see [security](security.md)
- HTTPS setup for a server, with an automatic certificate: see [deployment](deployment.md)
- Daily backups of the database and logos, and a tested restore: see [backups](backups.md)
- The finished application compared with the brief: see [brief check](brief-check.md)

Known limits:

- Nothing is deployed. A public certificate can only be tested with a real domain.
- Nothing was tested on a real Windows computer.
