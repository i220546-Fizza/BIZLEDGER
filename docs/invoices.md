# Cash memos

BizLedger calls its invoices cash memos on screen and on paper, except that a printed
sales tax one is still headed SALES TAX INVOICE, because buyers need a tax invoice to
claim the tax. The code, the API and
the web addresses still say `invoice`.

## Amounts

All arithmetic is in `backend/app/services/amounts.py`. The browser never
calculates: it asks the server for totals while you type.

For each line:

1. Quantity × unit price, rounded to two decimals, half up.
2. Less the line's discount.
3. Sales tax on what is left. If prices include tax, the tax is taken out of the
   amount instead: `amount × rate ÷ (100 + rate)`.

Totals are sums of the rounded lines, so a printed cash memo always adds up:
`grand total = subtotal − discount + sales tax`.

**Assumptions to confirm with your accountant:**

- Tax is charged after the discount. The specification does not say which.
- Discounts are amounts per line, not percentages or one discount for the whole cash memo.
- Zero-rated and exempt lines are both 0%.
- A tax rate applies by cash memo date.

A non-tax cash memo has no tax at all: the service ignores line tax categories, and
a database rule refuses a non-tax cash memo with tax on it.

## Life of a cash memo

```
Draft -> Pending approval -> Approved -> Sent
  ^            |                 |         |
  +-- sent back+                 +---------+--> Cancelled, or credited
```

- A person who may approve can also approve a draft directly.
- **Overdue** is not stored. It is shown when the due date has passed and
  something is still owed.
- Every change sends the version the user was looking at. If someone else changed
  the cash memo meanwhile, the server refuses, so nobody approves what they did not see.

**Approval** happens in one database transaction. It works out the tax again and
stops if the totals differ from the saved draft, takes the next number, and stores
copies of the seller, the buyer and the design. From then on:

- The service refuses edits, and database triggers refuse any change to the
  content, the lines or a credit note, even from outside the application.
- Later changes to the company, customer, rates or logo do not alter the cash memo.

**Numbers** come from one locked row per company and document type, so two
approvals at the same moment cannot get the same number, and a failed approval
gives its number back. A draft has no number, so deleting it leaves no gap.

**After approval:**

| | Use it when |
| --- | --- |
| Correct this cash memo | Something is wrong. All of it is credited, and a new draft opens with the same content. |
| Issue credit note | Part of the goods came back. You enter quantities; the amounts follow from the cash memo. |
| Cancel cash memo | It should not have been issued. It keeps its number and prints CANCELLED. |

Whether a cancelled sales tax cash memo or a credit note needs any filing is a
question for your tax adviser. BizLedger only keeps the record.

## PDF layout

The layout follows Everfine's printed sales tax invoice. The scan, its signature
and its customer details are kept out of this repository on purpose.

Portrait: heading in the centre, logo top right, buyer block left, seller
block right, a table whose column lines run down the page, a note and totals
below, a signature line, and a pale strip on the right with address, phones and
email.

**A4 or A5.** The paper size next to View PDF, Print and Download applies to all three,
and the browser remembers it. A5 has its own layout with 8 point text, so it is easier
to read than an A4 page shrunk to fit. In the print window, choose the same paper.
Documents sent by email, and reports, are A4.

Cash memos, credit notes, quotations and receipts print no company name, even when
the company has no logo. A draft cash memo has no DRAFT mark; it shows "Not issued yet" instead of a number.

Differences from the original, because the specification asks for them:

- Customer address, due date and discount are printed when a cash memo has them.
- "G.S.T. No. (If any)" is now "S.T.R.N.", and "Current Account No." is "Bank Details".
- A non-tax cash memo is headed NON-TAX CASH MEMO and has one amount column and no
  sales tax numbers.
- A cash memo made from a quotation shows the quotation number.
- Notes too long to fit under the table are printed on pages of their own.
- Long cash memos continue on numbered pages, each with the full heading.

Each company can set its colour, side strip, note and amount in words. The content
is put together in `app/documents/build.py` and drawn by `app/documents/layout.py`.
The font is Carlito, under the SIL Open Font License (`app/assets/fonts/OFL.txt`).
