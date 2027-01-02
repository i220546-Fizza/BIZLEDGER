# BizLedger compared with the original brief

Checked section by section at the end of Milestone 7. Everything in the brief that is
not listed here is built and was tested as described in [milestones](milestones.md).

## Built differently

| The brief says | What BizLedger does | Why |
| --- | --- | --- |
| Redis and Celery for background jobs when needed | Waiting emails are rows in PostgreSQL, and one small worker program sends them | Email is the only background job. The email and its log are saved together, and there is no extra service to run or back up. Celery can be added if heavier jobs come |
| Grand Total = Subtotal + Tax - Discount | The discount is taken off first, and tax is charged on what is left | Tax is then charged on the price the customer pays. **Ask your accountant.** The rule is in one place, `backend/app/services/amounts.py` |
| Invoice number is a field | The number is given automatically at approval. You can set the next number and the prefix | No two invoices get the same number, and deleted drafts leave no gaps |
| Tax rate is a field on the invoice | You choose a tax category per line. The rate comes from the company's rates and the invoice date | The brief also asks for rates by company and date |
| Customer address, NTN and STRN are fields on the invoice | They come from the customer's record and are copied into the invoice at approval | One place to correct them, and approved invoices stay as they were |
| Discount | An amount for each line, not a percentage or one discount for the whole document | Each line can have its own tax |
| Each company has its own invoice and quotation templates | One layout, based on the Everfine invoice, with each company's logo, colour, side strip, note, terms and amount in words | There is no template designer, and Hashir Associates uses the same layout |
| shadcn/ui | Components written in the same style and with the same building blocks, kept in the project | They follow the olive, teal and cream design |
| Overdue and Expired are statuses | They are worked out from the date and never stored | They are always right, without a nightly job |
| Soft deletion where appropriate | Customers, products, employees and companies are deactivated. Only drafts, unused categories and unused tax rates are really deleted | Issued documents always keep what they refer to |

## Missing or limited

- **Company details.** Addresses, phones, NTN, STRN, bank details and logos are empty until
  you enter them, because the brief asks not to invent them.
- **Permissions per role** can be changed by a developer, not on a screen.
- **Names and email addresses of people** cannot be edited after they are added.
- **Urdu text** is saved and shown on screen, but does not print in PDFs yet.
- **Refunds** are not recorded. A payment can be voided or left on the customer's account.
- **One currency** only. Amounts are not converted.
- **Mobile apps** can use the same API, but its sign-in keeps the refresh token in a
  cookie. A future app may prefer to receive it another way, which is a small addition.
- **Hosting.** The files and instructions are ready, and nothing is deployed.

## Not tested

- Docker Desktop on Windows. "Open BizLedger" and "Update BizLedger" were tried on Windows
  with a stand-in for Docker, and the other commands with PowerShell on Linux only.
- A real email provider. Email was tested with a test mail server.
- A public HTTPS certificate, which needs your domain.
- Safari and Firefox. The app was tested in Chrome.

## Questions for you

1. Is tax charged before or after a discount? (your accountant)
2. May Sales Employees issue quotations and edit customers without approval?
3. Should Accountants be able to edit customers?
4. Does Hashir Associates need a different invoice layout?
