type Figure = { label: string; parts: string[] }

const FIGURES: Figure[] = [
  { label: 'Total sales', parts: [] },
  { label: 'Outstanding receivables', parts: [] },
  { label: 'Total invoices', parts: ['Paid', 'Partially paid', 'Unpaid'] },
  { label: 'Total quotations', parts: ['Accepted'] },
]

function NoValue() {
  return (
    <>
      <span aria-hidden>–</span>
      <span className="sr-only">No data yet</span>
    </>
  )
}

/**
 * The headline figures. They stay blank until the invoice, quotation and payment
 * modules exist: a zero here would claim something the database cannot confirm.
 */
export function Figures() {
  return (
    <dl className="grid grid-cols-1 overflow-hidden rounded-lg border bg-border gap-px sm:grid-cols-2 xl:grid-cols-4">
      {FIGURES.map(({ label, parts }) => (
        <div key={label} className="bg-card px-4 py-4">
          <dt className="text-sm text-muted-foreground">{label}</dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">
            <NoValue />
          </dd>
          {parts.length > 0 && (
            <dd className="mt-3 border-t pt-2.5">
              <dl className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
                {parts.map((part) => (
                  <div key={part} className="flex gap-1.5">
                    <dt className="text-muted-foreground">{part}</dt>
                    <dd className="font-medium tabular-nums">
                      <NoValue />
                    </dd>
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
