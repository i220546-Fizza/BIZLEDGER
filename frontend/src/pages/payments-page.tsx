import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { DocumentFilters } from '@/features/documents/document-filters'
import { useDocumentFilters } from '@/features/documents/use-document-filters'
import { PaymentTable } from '@/features/payments/payment-table'
import { METHODS, usePayments } from '@/features/payments/use-payments'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'

export function PaymentsPage() {
  return (
    <CompanyRequired title="Payments" permission="payments.view">
      {(company) => <PaymentList key={company.id} company={company} />}
    </CompanyRequired>
  )
}

function PaymentList({ company }: { company: CompanySummary }) {
  const { filters, page, setFilter, setPage } = useDocumentFilters({}, METHODS)
  const { search, kind, date_from, date_to } = filters
  const query = { search, method: kind, date_from, date_to, page }
  const { data, error, isPending } = usePayments(company.id, query)
  const isFiltered = Object.values(filters).some(Boolean)

  return (
    <>
      <PageHeader
        title="Payments"
        description={company.name}
        action={
          can(company, 'payments.manage') && (
            <Button asChild>
              <Link to="/payments/new">Record payment</Link>
            </Button>
          )
        }
      />
      <DocumentFilters
        filters={filters}
        searchLabel="Search receipt, reference or customer"
        kinds={METHODS}
        kindLabel="Method"
        allKinds="All methods"
        onChange={setFilter}
      />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading payments" />}
      {data && (
        <>
          <PaymentTable
            payments={data.items}
            empty={isFiltered ? 'No payments match' : 'No payments yet'}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
