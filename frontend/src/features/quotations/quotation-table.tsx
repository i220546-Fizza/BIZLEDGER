import { Link } from 'react-router'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDay } from '@/lib/dates'
import { formatMoney } from '@/lib/money'
import { QuotationBadge } from './quotation-badge'
import type { QuotationSummary } from './use-quotations'

export function QuotationTable({
  quotations,
  empty,
  showCustomer = true,
}: {
  quotations: QuotationSummary[]
  empty: string
  showCustomer?: boolean
}) {
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Quotation</TableHead>
            {showCustomer && <TableHead>Customer</TableHead>}
            <TableHead>Date</TableHead>
            <TableHead>Valid until</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-right">Total</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {quotations.map((quotation) => (
            <TableRow key={quotation.id}>
              <TableCell className="whitespace-nowrap">
                <Link
                  to={`/quotations/${quotation.id}`}
                  className="font-medium text-primary underline-offset-2 hover:underline"
                >
                  {quotation.number ?? 'No number yet'}
                </Link>
              </TableCell>
              {showCustomer && (
                <TableCell className="min-w-40">{quotation.customer_name}</TableCell>
              )}
              <TableCell className="whitespace-nowrap">{formatDay(quotation.issue_date)}</TableCell>
              <TableCell className="whitespace-nowrap">
                {formatDay(quotation.valid_until)}
              </TableCell>
              <TableCell>
                <QuotationBadge status={quotation.status} />
              </TableCell>
              <TableCell className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(quotation.total)}
              </TableCell>
            </TableRow>
          ))}
          {quotations.length === 0 && (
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
