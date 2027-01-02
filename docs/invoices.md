# Invoices

A sale is written as one of two documents. Each has its own page, list and numbers.

| | Sales tax invoice | Cash memo |
| --- | --- | --- |
| For | Sales that charge sales tax | Simple sales without sales tax, usually paid on the spot |
| Heading | SALES TAX INVOICE | CASH MEMO |
| Prints | Names, addresses and NTN and STRN of both, and for each line the value, tax rate, tax and total | Buyer, items, prices and total. Empty details are left out |
| Needs before approval | The company's address, NTN and STRN | Nothing extra |
| Usual payment terms and days to pay | Filled in | Left blank |
| First numbers | ST-1 | NT-1 |

A company registered for sales tax must issue a tax invoice for taxable goods (section 23
of the Sales Tax Act 1990), so a cash memo is not a way to leave the tax out. Ask your tax
adviser which of your sales need one.

**BizLedger is not connected to FBR's digital invoicing.** Its PDFs carry no FBR invoice
number or QR code. Businesses that FBR requires to issue digital invoices also need that.

In the code, the API and the rest of these documents, both are invoices: `kind` is
`sales_tax` or `non_tax`.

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
| Correct this invoice or cash memo | Something is wrong. All of it is credited, and a new draft opens with the same content. |
| Issue credit note | Part of the goods came back. You enter quantities; the amounts follow from the invoice. |
| Cancel invoice or cash memo | It should not have been issued. It keeps its number and prints CANCELLED. |

Whether a cancelled sales tax invoice or a credit note needs any filing is a
question for your tax adviser. BizLedger only keeps the record.

## PDF layout

The layout follows Everfine's printed sales tax invoice. The scan, its signature
and its customer details are kept out of this repository on purpose.

Portrait: heading in the centre, logo top right, buyer block left, seller
block right, a table whose column lines run down the page, a note and totals
below, a signature line, and the address, phones and email along the bottom.

**A4 or A5.** The paper size next to View PDF, Print and Download applies to all three,
and the browser remembers it. A5 has its own layout with 8 point text, so it is easier
to read than an A4 page shrunk to fit. In the print window, choose the same paper.
Documents sent by email, and reports, are A4.

Invoices, credit notes, quotations and receipts print no company name, even when
the company has no logo. A draft invoice has no DRAFT mark; it shows "Not issued yet" instead of a number.

Differences from the original, because the specification asks for them:

- Customer address, due date and discount are printed when an invoice has them.
- "G.S.T. No. (If any)" is now "S.T.R.N.", and "Current Account No." is "Bank Details".
- A cash memo has one amount column and no sales tax numbers.
- A sales tax invoice shows the tax rate of each line.
- An invoice made from a quotation shows the quotation number.
- Notes too long to fit under the table are printed on pages of their own.
- Long invoices continue on numbered pages, each with the full heading.

Each company can set its colour, note and amount in words. The content
is put together in `app/documents/build.py` and drawn by `app/documents/layout.py`.
The font is Carlito, under the SIL Open Font License (`app/assets/fonts/OFL.txt`).
