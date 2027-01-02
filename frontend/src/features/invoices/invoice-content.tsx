import { DocumentView } from '@/features/documents/document-view'
import { formatDay } from '@/lib/dates'
import { formatMoney, isZero } from '@/lib/money'
import type { Invoice } from './use-invoices'

export function InvoiceContent({ invoice }: { invoice: Invoice }) {
  return (
    <DocumentView
      content={invoice}
      facts={[
        [invoice.kind === 'sales_tax' ? 'Invoice date' : 'Memo date', formatDay(invoice.issue_date)],
        ['Due date', invoice.due_date && formatDay(invoice.due_date)],
        ['PO number', invoice.po_number],
        ['Payment terms', invoice.payment_terms],
      ]}
      footer={
        !(isZero(invoice.amount_credited) && isZero(invoice.amount_paid)) && (
          <dl className="mt-1.5 ml-auto w-full max-w-xs space-y-1.5 text-sm tabular-nums">
            {[
              ['Credited', invoice.amount_credited],
              ['Paid', invoice.amount_paid],
            ].map(
              ([label, amount]) =>
                !isZero(amount) && (
                  <div key={label} className="flex justify-between">
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd>−{formatMoney(amount)}</dd>
                  </div>
                ),
            )}
            <div className="flex justify-between font-semibold">
              <dt>Balance</dt>
              <dd>{formatMoney(invoice.balance)}</dd>
            </div>
          </dl>
        )
      }
    />
  )
}
