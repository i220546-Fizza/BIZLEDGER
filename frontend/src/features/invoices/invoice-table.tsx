import { Link } from 'react-router'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatDay } from '@/lib/dates'
import { formatMoney } from '@/lib/money'
import { StatusBadge } from './status-badge'
import type { InvoiceSummary } from './use-invoices'

export function InvoiceTable({
  invoices,
  empty,
  showCustomer = true,
}: {
  invoices: InvoiceSummary[]
  empty: string
  showCustomer?: boolean
}) {
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Cash memo</TableHead>
            {showCustomer && <TableHead>Customer</TableHead>}
            <TableHead>Date</TableHead>
            <TableHead>Due</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-right">Total</TableHead>
            <TableHead className="text-right">Balance</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {invoices.map((invoice) => (
            <TableRow key={invoice.id}>
              <TableCell className="whitespace-nowrap">
                <Link
                  to={`/invoices/${invoice.id}`}
                  className="font-medium text-primary underline-offset-2 hover:underline"
                >
                  {invoice.number ?? 'No number yet'}
                </Link>
                {invoice.kind === 'non_tax' && (
                  <span className="block text-xs text-muted-foreground">Non-tax</span>
                )}
                {invoice.po_number && (
                  <span className="block text-xs text-muted-foreground">
                    PO {invoice.po_number}
                  </span>
                )}
              </TableCell>
              {showCustomer && <TableCell className="min-w-40">{invoice.customer_name}</TableCell>}
              <TableCell className="whitespace-nowrap">{formatDay(invoice.issue_date)}</TableCell>
              <TableCell className="whitespace-nowrap">
                {invoice.due_date && formatDay(invoice.due_date)}
              </TableCell>
              <TableCell>
                <StatusBadge status={invoice.status} />
              </TableCell>
              <TableCell className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(invoice.total)}
              </TableCell>
              <TableCell className="text-right whitespace-nowrap tabular-nums">
                {/* Nothing is owed on a draft or a cancelled invoice. */}
                {!['draft', 'pending_approval', 'cancelled'].includes(invoice.status) &&
                  formatMoney(invoice.balance)}
              </TableCell>
            </TableRow>
          ))}
          {invoices.length === 0 && (
            <TableRow>
              <TableCell colSpan={7} className="py-10 text-center text-muted-foreground">
                {empty}
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  )
}
