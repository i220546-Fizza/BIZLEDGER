import { useState } from 'react'

function lastTwelveMonths(today: Date): Date[] {
  return Array.from(
    { length: 12 },
    (_, index) => new Date(today.getFullYear(), today.getMonth() - 11 + index, 1),
  )
}

const monthFormat = new Intl.DateTimeFormat('en', { month: 'short' })

/** The revenue chart's axis, with nothing plotted until invoices exist. */
export function RevenueFrame() {
  const [months] = useState(() => lastTwelveMonths(new Date()))
  return (
    <div className="flex flex-1 flex-col px-4 pt-5 pb-3">
      <div className="relative min-h-52 flex-1 border-b border-input">
        <div aria-hidden className="absolute inset-0 flex flex-col justify-between">
          {[0, 1, 2, 3].map((line) => (
            <div key={line} className="border-t border-border/70" />
          ))}
          <div />
        </div>
        <p className="absolute inset-0 flex items-center justify-center px-4 text-center text-sm text-muted-foreground">
          <span className="bg-card px-3 py-1">
            Monthly revenue will be drawn here from approved invoices.
          </span>
        </p>
      </div>
      <ol aria-hidden className="mt-2 grid grid-cols-12 text-center text-xs text-muted-foreground">
        {months.map((month, index) => (
          <li key={month.toISOString()} className={index % 2 ? 'hidden sm:block' : 'col-span-2 sm:col-span-1'}>
            {monthFormat.format(month)}
          </li>
        ))}
      </ol>
    </div>
  )
}
