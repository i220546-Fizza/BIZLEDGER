import { Link } from 'react-router'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDay } from '@/lib/dates'
import { formatMoney, formatQuantity } from '@/lib/money'
import { cn } from '@/lib/utils'
import type { Cell, Column, Report } from './use-report'

const PATHS = { invoice: 'invoices', payment: 'payments', customer: 'customers' }
const monthFormat = new Intl.DateTimeFormat('en', {
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})

function show(value: Cell, kind: Column['kind']): string {
  if (value === null) return ''
  const text = String(value)
  switch (kind) {
    case 'money':
      return formatMoney(text)
    case 'percent':
      return `${formatQuantity(text)}%`
    case 'date':
      return formatDay(text)
    case 'month':
      return monthFormat.format(new Date(`${text}T00:00:00Z`))
    case 'year':
      return text.slice(0, 4)
    default:
      return text
  }
}

const isNumber = (kind: Column['kind']) => ['count', 'money', 'percent'].includes(kind)
const alignment = (kind: Column['kind']) =>
  isNumber(kind) ? 'text-right whitespace-nowrap tabular-nums' : kind !== 'text' && 'whitespace-nowrap'

export function ReportTable({ report }: { report: Report }) {
  const { columns, rows, totals } = report
  // The first text column names the record of the row.
  const linked = columns.findIndex(({ kind }) => kind === 'text')
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            {columns.map(({ label, kind }) => (
              <TableHead key={label} className={cn(isNumber(kind) && 'text-right')}>
                {label}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map(({ cells, record }, row) => (
            <TableRow key={row}>
              {columns.map(({ label, kind }, index) => {
                const text = show(cells[index], kind)
                return (
                  <TableCell key={label} className={cn(alignment(kind))}>
                    {record && index === linked ? (
                      <Link
                        to={`/${PATHS[record.type]}/${record.id}`}
                        className="font-medium text-primary underline-offset-2 hover:underline"
                      >
                        {text}
                      </Link>
                    ) : (
                      text
                    )}
                  </TableCell>
                )
              })}
            </TableRow>
          ))}
          {rows.length === 0 && (
            <TableRow>
              <TableCell
                colSpan={columns.length}
                className="py-10 text-center text-muted-foreground"
              >
                Nothing to report for these dates
              </TableCell>
            </TableRow>
          )}
        </TableBody>
        {totals && (
          <tfoot className="border-t-2 bg-muted font-semibold">
            <TableRow>
              {columns.map(({ label, kind }, index) => (
                <TableCell key={label} className={cn(alignment(kind))}>
                  {/* The first cell is the word Total, whatever its column holds. */}
                  {index === 0 ? totals[0] : show(totals[index], kind)}
                </TableCell>
              ))}
            </TableRow>
          </tfoot>
        )}
      </Table>
    </div>
  )
}
