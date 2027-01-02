# Payments

## Recording

A payment belongs to a customer and has a date, a method, an amount, and if you
like a reference and notes. It gets a receipt number (RC-1, or your own prefix).

The amount is applied to one or more unpaid cash memos. The form suggests the
cash memo you came from, or the oldest first, and you can change every amount.
Whatever is not applied stays **on account** and can be used for a later cash memo.

| Paid so far | Status of the cash memo |
| --- | --- |
| Nothing | Approved, Sent or Overdue |
| Some | Partially paid, or Overdue after the due date |
| All that is left after credit notes | Paid |

## What cannot happen

- **More than is owed or received.** The server checks the cash memo's balance and
  the payment's amount while both are locked. The database compares the sums again
  at the end of each transaction.
- **The same payment twice by accident.** Each form has its own id, so pressing the
  button twice, or repeating a request after a lost connection, records one payment.
  If a payment of the same customer has the same date, amount and method or reference,
  BizLedger asks before it records another one.
- **A silent change.** The database refuses to change or delete a recorded payment.

## Correcting

- **Change cash memos** moves a payment, or part of it, to other cash memos or back to
  the account. The payment itself stays as it is.
- **Void payment** takes back one that was recorded by mistake. It needs a reason,
  keeps its number, and its cash memos are unpaid again. The receipt then prints VOID.
- **A paid cash memo that was wrong:** take the payment off it first, then correct or
  credit the cash memo, and apply the payment again.

## Customer account and ledger

The customer page shows what is outstanding, how much of it is overdue, and money on
account. The ledger lists every approved cash memo, credit note and payment with a
running balance. With a start date it begins with the opening balance.

## Assumptions to confirm

- "Tax withheld by customer" is a method, because customers in Pakistan often deduct
  income tax when they pay. It settles the cash memo, but it is not money you received,
  so it is listed under its own name in the payments report.
- Admins, Managers and Accountants record payments. Sales Employees and Viewers see them.
- A payment cannot have a future date. A post-dated cheque is recorded when it clears.
- All amounts are in one currency.
