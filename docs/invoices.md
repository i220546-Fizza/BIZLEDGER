# Invoices

## Amounts

All arithmetic is in `backend/app/services/amounts.py`. The browser never
calculates: it asks the server for totals while you type.

For each line:

1. Quantity × unit price, rounded to two decimals, half up.
2. Less the line's discount.
3. Sales tax on what is left. If prices include tax, the tax is taken out of the
   amount instead: `amount × rate ÷ (100 + rate)`.

Totals are sums of the rounded lines, so a printed invoice always adds up:
`grand total = subtotal − discount + sales tax`.

**Assumptions to confirm with your accountant:**

- Tax is charged after the discount. The specification does not say which.
- Discounts are amounts per line, not percentages or one discount for the whole invoice.
- Zero-rated and exempt lines are both 0%.
- A tax rate applies by invoice date.

A non-tax invoice has no tax at all: the service ignores line tax categories, and
a database rule refuses a non-tax invoice with tax on it.

## Life of an invoice

```
Draft -> Pending approval -> Approved -> Sent
  ^            |                 |         |
  +-- sent back+                 +---------+--> Cancelled, or credited
```

- A person who may approve can also approve a draft directly.
- **Overdue** is not stored. It is shown when the due date has passed and
  something is still owed.
- Every change sends the version the user was looking at. If someone else changed
  the invoice meanwhile, the server refuses, so nobody approves what they did not see.

**Approval** happens in one database transaction. It works out the tax again and
stops if the totals differ from the saved draft, takes the next number, and stores
copies of the seller, the buyer and the design. From then on:

- The service refuses edits, and database triggers refuse any change to the
  content, the lines or a credit note, even from outside the application.
- Later changes to the company, customer, rates or logo do not alter the invoice.

**Numbers** come from one locked row per company and document type, so two
approvals at the same moment cannot get the same number, and a failed approval
gives its number back. A draft has no number, so deleting it leaves no gap.

**After approval:**

| | Use it when |
| --- | --- |
| Correct this invoice | Something is wrong. All of it is credited, and a new draft opens with the same content. |
| Issue credit note | Part of the goods came back. You enter quantities; the amounts follow from the invoice. |
| Cancel invoice | It should not have been issued. It keeps its number and prints CANCELLED. |

Whether a cancelled sales tax invoice or a credit note needs any filing is a
question for your tax adviser. BizLedger only keeps the record.

## PDF layout

The layout follows Everfine's printed sales tax invoice. The scan, its signature
and its customer details are kept out of this repository on purpose.

A4 portrait: heading in the centre, logo top right, buyer block left, seller
block right, a table whose column lines run down the page, a note and totals
below, a signature line, and a pale strip on the right with address, phones and
email.

Invoices, credit notes, quotations and receipts print no company name, even when
the company has no logo. A draft invoice has no DRAFT mark; it shows "Not issued yet" instead of a number.

Differences from the original, because the specification asks for them:

- Customer address, due date and discount are printed when an invoice has them.
- "G.S.T. No. (If any)" is now "S.T.R.N.", and "Current Account No." is "Bank Details".
- A non-tax invoice is headed NON-TAX INVOICE and has one amount column and no
  sales tax numbers.
- An invoice made from a quotation shows the quotation number.
- Notes too long to fit under the table are printed on pages of their own.
- Long invoices continue on numbered pages, each with the full heading.

Each company can set its colour, side strip, note and amount in words. The content
is put together in `app/documents/build.py` and drawn by `app/documents/layout.py`.
The font is Carlito, under the SIL Open Font License (`app/assets/fonts/OFL.txt`).
