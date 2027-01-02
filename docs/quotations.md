# Quotations

Amounts, tax and rounding are the same as on [cash memos](invoices.md), and use the
same code.

## Life of a quotation

```
Draft -> Sent -> Accepted -> Converted to invoice
          |  \-> Rejected
          +----> Expired
```

- **Issue quotation** gives the draft its number (QT-1, or your own prefix) and
  locks it, in the application and in the database. The status becomes Sent.
  Then email it to the customer, or give them the PDF yourself.
- **Accepted** records the date the customer agreed and their PO number, if any.
  You can enter it late, but the date cannot be after the valid-until date.
- **Rejected** records the reason.
- **Expired** is not stored. It is shown once the valid-until date has passed
  without an answer.
- **Undo the answer** returns an accepted or rejected quotation to Sent, if the
  answer was recorded by mistake. The history keeps every step.
- **Duplicate** makes a new draft dated today, valid for as many days as the original.

## Converting to a cash memo

An accepted quotation becomes a cash memo draft with the same items, prices,
discounts and notes, and the customer's PO number. The quotation's terms are not
copied. The cash memo is dated today and keeps the quotation's number, which is also
printed on it. It then needs approval like any other cash memo.

**It happens once.** The quotation is locked while the cash memo is made, so two
clicks at the same moment make one cash memo. A unique index in the database also
refuses a second one. If the draft cash memo is deleted, or the cash memo is
cancelled, the quotation returns to Accepted and can be converted again.

**The total can differ from the quoted one.** Tax follows the cash memo date, so a
rate that changed since the quotation changes the total. The cash memo page then
shows the quoted total next to it.

## Assumptions to confirm

- Issuing needs no separate approval, because the specification does not mention one.
- Everyone except a Viewer can write, issue and convert quotations.
- A quotation can be issued without the company's NTN and STRN. The cash memo cannot
  be approved without them if it has sales tax.
- An expired quotation cannot be accepted with a later date. Duplicate it instead.

## PDF

It uses the company's cash memo layout, with the heading QUOTATION, the valid-until
date and the terms. Bank details, CNIC and the PO line are left out, because a
quotation does not ask for payment. Long terms are printed on pages of their own.
