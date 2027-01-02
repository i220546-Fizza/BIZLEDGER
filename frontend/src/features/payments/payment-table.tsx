import { Link } from 'react-router'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDay } from '@/lib/dates'
import { formatMoney, isZero } from '@/lib/money'
import { cn } from '@/lib/utils'
import { METHODS, type PaymentSummary } from './use-payments'

export function PaymentTable({
  payments,
  empty,
  showCustomer = true,
  invoiceId,
}: {
  payments: PaymentSummary[]
  empty: string
  showCustomer?: boolean
  /** Adds what each payment settled of this invoice. */
  invoiceId?: string
}) {
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Receipt</TableHead>
            {showCustomer && <TableHead>Customer</TableHead>}
            <TableHead>Date</TableHead>
            <TableHead>Method</TableHead>
            <TableHead className="text-right">Amount</TableHead>
            <TableHead className="text-right">{invoiceId ? 'For this cash memo' : 'On account'}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {payments.map((payment) => {
            const last = invoiceId
              ? payment.allocations.find((row) => row.invoice_id === invoiceId)?.amount
              : payment.unapplied
            return (
              <TableRow key={payment.id}>
                <TableCell className="whitespace-nowrap">
                  <Link
                    to={`/payments/${payment.id}`}
                    className="font-medium text-primary underline-offset-2 hover:underline"
                  >
                    {payment.number}
                  </Link>{' '}
                  {payment.is_void && <Badge>Voided</Badge>}
                </TableCell>
                {showCustomer && <TableCell className="min-w-40">{payment.customer_name}</TableCell>}
                <TableCell className="whitespace-nowrap">{formatDay(payment.paid_on)}</TableCell>
                <TableCell>
                  {METHODS[payment.method]}
                  {payment.reference && (
                    <span className="block text-xs break-all text-muted-foreground">
                      {payment.reference}
                    </span>
                  )}
                </TableCell>
                <TableCell
                  className={cn(
                    'text-right whitespace-nowrap tabular-nums',
                    payment.is_void && 'line-through',
                  )}
                >
                  {formatMoney(payment.amount)}
                </TableCell>
                <TableCell className="text-right whitespace-nowrap tabular-nums">
                  {last && !isZero(last) && formatMoney(last)}
                </TableCell>
              </TableRow>
            )
          })}
          {payments.length === 0 && (
            <TableRow>
              <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">
                {empty}
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  )
}
