import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { DocumentFilters } from '@/features/documents/document-filters'
import { useDocumentFilters } from '@/features/documents/use-document-filters'
import { InvoiceTable } from '@/features/invoices/invoice-table'
import { KINDS, STATUSES, useInvoices } from '@/features/invoices/use-invoices'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'

// Payments arrive with a later milestone, so no invoice can have these yet.
const UNUSED = ['partially_paid', 'paid']
const SHOWN_STATUSES = Object.fromEntries(
  Object.entries(STATUSES).filter(([value]) => !UNUSED.includes(value)),
)

export function InvoicesPage() {
  return (
    <CompanyRequired title="Invoices" permission="invoices.view">
      {(company) => <InvoiceList key={company.id} company={company} />}
    </CompanyRequired>
  )
}

function InvoiceList({ company }: { company: CompanySummary }) {
  const { filters, page, setFilter, setPage } = useDocumentFilters(STATUSES, KINDS)
  const { data, error, isPending } = useInvoices(company.id, { ...filters, page })
  const isFiltered = Object.values(filters).some(Boolean)

  return (
    <>
      <PageHeader
        title="Invoices"
        description={company.name}
        action={
          can(company, 'invoices.create') && (
            <Button asChild>
              <Link to="/invoices/new">New invoice</Link>
            </Button>
          )
        }
      />
      <DocumentFilters
        filters={filters}
        statuses={SHOWN_STATUSES}
        kinds={KINDS}
        onChange={setFilter}
      />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading invoices" />}
      {data && (
        <>
          <InvoiceTable
            invoices={data.items}
            empty={isFiltered ? 'No invoices match' : 'No invoices yet'}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
