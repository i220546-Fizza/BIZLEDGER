import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { PageSection } from '@/features/documents/document-history'
import { errorMessage } from '@/lib/api'
import { formatMoney } from '@/lib/money'
import { useCustomerBalance } from './use-payments'

/** What a customer owes, and the way to their ledger. */
export function CustomerAccount({
  company,
  customerId,
}: {
  company: CompanySummary
  customerId: string
}) {
  const { data, error } = useCustomerBalance(company.id, customerId)
  return (
    <PageSection title="Account">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && (
        <dl className="mb-4 grid gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-3">
          {[
            ['Outstanding', data.outstanding],
            ['Of which overdue', data.overdue],
            ['Money on account', data.unapplied],
          ].map(([label, amount]) => (
            <div key={label} className="bg-card px-4 py-3">
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="mt-1 text-lg font-semibold tabular-nums">{formatMoney(amount)}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="flex flex-wrap gap-2">
        {can(company, 'payments.manage') && (
          <Button asChild>
            <Link to={`/payments/new?customer=${customerId}`}>Record payment</Link>
          </Button>
        )}
        <Button variant="outline" asChild>
          <Link to={`/customers/${customerId}/ledger`}>Open ledger</Link>
        </Button>
      </div>
    </PageSection>
  )
}
