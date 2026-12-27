# Sales tax invoice layout (Everfine Printers)

Notes from the reference invoice, for Milestone 4. The scan, its signature and
its customer details are kept out of this repository on purpose.

A4 portrait, with a pale vertical strip down the right side.

- **Top:** "SALES TAX INVOICE" large and centred, company logo at the top right.
- **Left block:** Inv. No., Date, Buyer's Name, buyer NTN No., buyer G.S.T. No. (if any).
- **Right block:** PO No., then the seller's Sales Tax No., N.T.N. No., C.N.I.C. No.
  and Current Account No.
- **Table:** Qty., Description of Goods, Price, Value Excluding Sales Tax, Total
  Sales Tax Payable, Value Including Sales Tax. Column rules run the full height
  of the page body, with no horizontal lines between items. Amounts are
  right-aligned with two decimals.
- **Under the table:** a note at the left, "TOTAL AMOUNT", then one total under
  each of the last three columns.
- **Bottom left:** signature line.
- **Right strip:** address and phone numbers at the bottom, emails set vertically.

To settle in Milestone 4:

- The reference has no place for a discount or the customer's address, which the
  specification asks for.
- The seller's CNIC is on the reference but not in the specification, so the
  company profile needs an optional field for it.
- The note under the table should be editable for each company.
