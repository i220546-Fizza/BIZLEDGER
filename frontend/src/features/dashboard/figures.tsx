import { formatMoney } from '@/lib/money'
import type { Dashboard } from './use-dashboard'

type Figure = { label: string; value: string; hint?: string; parts?: [string, number][] }

/** The headline figures. */
export function Figures({ data }: { data: Dashboard }) {
  const figures: Figure[] = [
    {
      label: 'Total sales',
      value: formatMoney(data.total_sales),
      hint: 'Excluding sales tax, after credit notes',
    },
    {
      label: 'Outstanding receivables',
      value: formatMoney(data.outstanding),
      hint: 'Including sales tax',
    },
    {
      label: 'Approved invoices and cash memos',
      value: String(data.invoices),
      parts: [
        ['Paid', data.paid],
        ['Partially paid', data.partially_paid],
        ['Unpaid', data.unpaid],
        ['Credited in full', data.credited],
        ['Overdue', data.overdue],
      ],
    },
    {
      label: 'Issued quotations',
      value: String(data.quotations.issued),
      parts: [
        ['Waiting for an answer', data.quotations.open],
        ['Accepted', data.quotations.accepted],
        ['Rejected', data.quotations.rejected],
        ['Expired', data.quotations.expired],
      ],
    },
  ]
  return (
    <dl className="grid grid-cols-1 gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-2 xl:grid-cols-4">
      {figures.map(({ label, value, hint, parts }) => (
        <div key={label} className="bg-card px-4 py-4">
          <dt className="text-sm text-muted-foreground">{label}</dt>
          <dd className="mt-1 text-2xl font-semibold break-words tabular-nums">
            {value}
          </dd>
          {hint && <dd className="mt-1 text-xs text-muted-foreground">{hint}</dd>}
          {parts && (
            <dd className="mt-2">
              <dl className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
                {parts.map(([part, count]) => (
                  <div key={part} className="flex gap-1.5">
                    <dt className="text-muted-foreground">{part}</dt>
                    <dd className="font-medium tabular-nums">{count}</dd>
                  </div>
                ))}
              </dl>
            </dd>
          )}
        </div>
      ))}
    </dl>
  )
}
