import { Link } from 'react-router'
import { useCompanySelection } from '@/features/companies/company-context'
import { METHODS } from '@/features/payments/use-payments'
import { formatDay } from '@/lib/dates'
import { formatMoney } from '@/lib/money'
import { EmptyState, Panel } from './panel'
import type { Dashboard } from './use-dashboard'

export function RecentPayments({ payments }: { payments: Dashboard['recent_payments'] }) {
  const { selected, select } = useCompanySelection()
  return (
    <Panel title="Recent payments">
      {payments.length === 0 ? (
        <EmptyState>No payments yet</EmptyState>
      ) : (
        <ul className="divide-y text-sm">
          {payments.map((payment) => (
            <li key={payment.id} className="flex justify-between gap-4 px-4 py-3">
              <div className="min-w-0">
                <Link
                  to={`/payments/${payment.id}`}
                  onClick={() => select(payment.company_id)}
                  className="font-medium text-primary underline-offset-2 hover:underline"
                >
                  {payment.number}
                </Link>{' '}
                {payment.customer_name}
                <span className="block text-xs text-muted-foreground">
                  {formatDay(payment.paid_on)}, {METHODS[payment.method]}
                  {!selected && `, ${payment.company_name}`}
                </span>
              </div>
              <span className="tabular-nums">{formatMoney(payment.amount)}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  )
}
