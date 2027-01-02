import { Link } from 'react-router'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCompanySelection } from '@/features/companies/company-context'
import { StatusBadge } from '@/features/invoices/status-badge'
import { DOCUMENTS } from '@/features/invoices/use-invoices'
import { formatMoney } from '@/lib/money'
import { EmptyState, Panel } from './panel'
import type { Dashboard } from './use-dashboard'

const linkClass = 'font-medium text-primary underline-offset-2 hover:underline'

export function RecentInvoices({ invoices }: { invoices: Dashboard['recent_invoices'] }) {
  const { selected, select } = useCompanySelection()
  return (
    <Panel title="Recent invoices and cash memos">
      {invoices.length === 0 ? (
        <EmptyState>No invoices or cash memos yet</EmptyState>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Number</TableHead>
              <TableHead>Customer</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Total</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {invoices.map((invoice) => (
              <TableRow key={invoice.id}>
                <TableCell className="whitespace-nowrap">
                  {/* Opening a record also selects the company it belongs to. */}
                  <Link
                    to={`${DOCUMENTS[invoice.kind].path}/${invoice.id}`}
                    onClick={() => select(invoice.company_id)}
                    className={linkClass}
                  >
                    {invoice.number ?? 'No number yet'}
                  </Link>
                  <span className="block text-xs text-muted-foreground">
                    {DOCUMENTS[invoice.kind].name}
                  </span>
                  {!selected && (
                    <span className="block text-xs text-muted-foreground">
                      {invoice.company_name}
                    </span>
                  )}
                </TableCell>
                <TableCell>{invoice.customer_name}</TableCell>
                <TableCell>
                  <StatusBadge status={invoice.status} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatMoney(invoice.total)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Panel>
  )
}

export function TopCustomers({ customers }: { customers: Dashboard['top_customers'] }) {
  const { select } = useCompanySelection()
  return (
    <Panel title="Top customers">
      {customers.length === 0 ? (
        <EmptyState>Customers with the highest sales will be listed here.</EmptyState>
      ) : (
        <ol className="divide-y text-sm">
          {customers.map((customer) => (
            <li key={customer.customer_id} className="flex justify-between gap-4 px-4 py-3">
              <Link
                to={`/customers/${customer.customer_id}`}
                onClick={() => select(customer.company_id)}
                className={linkClass}
              >
                {customer.name}
              </Link>
              <span className="tabular-nums">{formatMoney(customer.amount)}</span>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  )
}
