import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { cn } from '@/lib/utils'
import { formatMoney } from '@/lib/money'
import type { check, Shares, Target } from './allocate'

/** How much of a payment goes to each invoice. */
export function AllocationTable({
  targets,
  shares,
  result,
  onChange,
}: {
  targets: Target[]
  shares: Shares
  result: ReturnType<typeof check>
  onChange: (shares: Shares) => void
}) {
  const isOver = result.left.startsWith('-')
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Invoice or cash memo</TableHead>
            <TableHead className="text-right">Left to pay</TableHead>
            <TableHead className="w-44">Use from this payment</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {targets.map(({ id, number, detail, available }) => (
            <TableRow key={id}>
              <TableCell>
                <span className="font-medium whitespace-nowrap">{number}</span>
                <span className="block text-xs text-muted-foreground">{detail}</span>
              </TableCell>
              <TableCell className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(available)}
              </TableCell>
              <TableCell>
                <Input
                  aria-label={`Amount for ${number}`}
                  aria-invalid={result.errors[id] ? true : undefined}
                  aria-describedby={result.errors[id] ? `${id}-error` : undefined}
                  inputMode="decimal"
                  placeholder="0.00"
                  className="min-w-28 text-right"
                  value={shares[id] ?? ''}
                  onChange={(event) => onChange({ ...shares, [id]: event.target.value })}
                />
                {result.errors[id] && (
                  <p id={`${id}-error`} className="mt-1 text-xs text-destructive">
                    {result.errors[id]}
                  </p>
                )}
              </TableCell>
            </TableRow>
          ))}
          {targets.length === 0 && (
            <TableRow>
              <TableCell colSpan={3} className="py-8 text-center text-muted-foreground">
                No unpaid invoices or cash memos. The payment stays on the customer's account.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
      <dl className="flex flex-wrap justify-end gap-x-8 gap-y-1 border-t px-4 py-3 text-sm tabular-nums">
        <div className="flex gap-2">
          <dt className="text-muted-foreground">Applied</dt>
          <dd>{formatMoney(result.applied)}</dd>
        </div>
        <div className={cn('flex gap-2 font-medium', isOver && 'text-destructive')}>
          <dt>{isOver ? 'More than the payment by' : 'Stays on account'}</dt>
          <dd>{formatMoney(result.left.replace('-', ''))}</dd>
        </div>
      </dl>
    </div>
  )
}
