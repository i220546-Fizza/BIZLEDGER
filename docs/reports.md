# Reports

Each report can be limited by date and saved as CSV or PDF. CSV holds plain numbers
for a spreadsheet.

| Report | Dates go by | Counts |
| --- | --- | --- |
| Daily, monthly, annual sales; by customer; by company | Cash memo date | Approved cash memos, without cancelled ones, less credit notes |
| Sales tax | Cash memo date | The same, for sales tax cash memos, by month, category and rate |
| Payments received | Payment date | Payments that were not voided |
| Paid, unpaid, overdue cash memos | Cash memo date | Their status now |
| Outstanding receivables | Cash memo date | What is owed today, by how late it is |
| Quotation conversion | Quotation date | Issued quotations. Rate = converted out of all issued |
| Customer ledger (from the customer page) | Date of each entry | Cash memos, credit notes and payments with a running balance |

The dashboard uses the same rules, so its totals match the reports for all dates.

## Assumptions to confirm

- **A credit note is taken off on the date of its cash memo**, not on its own date. The
  sales of a past month can therefore still go down. Your tax adviser may want credit
  notes in the month they were issued. Ask before you use the tax report for a return.
- Tax is counted when it is invoiced, not when the customer pays.
- A cash memo without a due date is never overdue.
- Admins, Managers, Accountants and Viewers see reports. Sales Employees do not.
- A report shows at most 5,000 rows. Choose fewer days for a longer one.
