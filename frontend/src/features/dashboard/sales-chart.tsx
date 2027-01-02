import { useState } from 'react'
import { cn } from '@/lib/utils'
import { formatMoney } from '@/lib/money'
import { EmptyState } from './panel'
import type { Dashboard } from './use-dashboard'

const format = (options: Intl.DateTimeFormatOptions) => {
  const formatter = new Intl.DateTimeFormat('en', { ...options, timeZone: 'UTC' })
  return (month: string) => formatter.format(new Date(`${month}T00:00:00Z`))
}
const shortMonth = format({ month: 'short' })
const fullMonth = format({ month: 'long', year: 'numeric' })
const compact = new Intl.NumberFormat('en', { notation: 'compact' })

/** The next round number at or above the highest month: 1, 2 or 5 times a power of ten. */
function axisTop(highest: number): number {
  const power = 10 ** Math.floor(Math.log10(highest))
  return [1, 2, 5, 10].map((step) => step * power).find((top) => top >= highest) ?? highest
}

export function SalesChart({ months }: { months: Dashboard['months'] }) {
  const [active, setActive] = useState<number | null>(null)
  // Only bar heights use numbers. Every amount shown comes from the server's text.
  const values = months.map(({ amount }) => Number(amount))
  const highest = Math.max(...values)
  if (highest <= 0) {
    return <EmptyState>Sales from approved invoices and cash memos in the last 12 months appear here.</EmptyState>
  }
  const top = axisTop(highest)
  const shown = active === null ? null : months[active]

  return (
    <div className="flex flex-1 flex-col px-4 pt-3 pb-3">
      <p aria-live="polite" className="h-6 text-sm tabular-nums">
        {shown ? (
          <>
            {fullMonth(shown.month)}: <strong>{formatMoney(shown.amount)}</strong>
          </>
        ) : (
          <span className="text-muted-foreground">Point at a month to see its sales.</span>
        )}
      </p>
      <div className="mt-2 flex min-h-52 flex-1 gap-2">
        <ol
          aria-hidden
          className="flex w-10 flex-col justify-between pb-6 text-right text-xs text-muted-foreground tabular-nums"
        >
          {[top, top / 2, 0].map((tick) => (
            <li key={tick} className="h-0 leading-0">
              {compact.format(tick)}
            </li>
          ))}
        </ol>
        <div className="relative flex-1">
          <div aria-hidden className="absolute inset-x-0 top-0 bottom-6 flex flex-col justify-between">
            <div className="border-t border-border/70" />
            <div className="border-t border-border/70" />
            <div className="border-t border-input" />
          </div>
          <ol className="relative grid h-full grid-cols-12" onMouseLeave={() => setActive(null)}>
            {months.map(({ month, amount }, index) => (
              <li key={month} className="flex min-w-0 flex-col">
                <button
                  type="button"
                  aria-label={`${fullMonth(month)}: ${formatMoney(amount)}`}
                  className="flex min-h-0 flex-1 cursor-default items-end justify-center outline-none"
                  onMouseEnter={() => setActive(index)}
                  onFocus={() => setActive(index)}
                  onBlur={() => setActive(null)}
                  onClick={() => setActive(index)}
                >
                  <span
                    className={cn(
                      'w-3/5 max-w-7 rounded-t-sm bg-primary',
                      active !== null && active !== index && 'opacity-45',
                    )}
                    style={{ height: `${Math.max(0, (values[index] / top) * 100)}%` }}
                  />
                </button>
                <span
                  aria-hidden
                  className={cn(
                    'h-6 pt-1.5 text-center text-xs text-muted-foreground',
                    index % 2 && 'invisible sm:visible',
                  )}
                >
                  {shortMonth(month)}
                </span>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </div>
  )
}
