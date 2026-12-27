import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { DocumentFilters } from '@/features/documents/document-filters'
import { useDocumentFilters } from '@/features/documents/use-document-filters'
import { QuotationTable } from '@/features/quotations/quotation-table'
import { STATUSES, useQuotations } from '@/features/quotations/use-quotations'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'

export function QuotationsPage() {
  return (
    <CompanyRequired title="Quotations" permission="quotations.view">
      {(company) => <QuotationList key={company.id} company={company} />}
    </CompanyRequired>
  )
}

function QuotationList({ company }: { company: CompanySummary }) {
  const { filters, page, setFilter, setPage } = useDocumentFilters(STATUSES)
  const { data, error, isPending } = useQuotations(company.id, { ...filters, page })
  const isFiltered = Object.values(filters).some(Boolean)

  return (
    <>
      <PageHeader
        title="Quotations"
        description={company.name}
        action={
          can(company, 'quotations.manage') && (
            <Button asChild>
              <Link to="/quotations/new">New quotation</Link>
            </Button>
          )
        }
      />
      <DocumentFilters filters={filters} statuses={STATUSES} onChange={setFilter} />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading quotations" />}
      {data && (
        <>
          <QuotationTable
            quotations={data.items}
            empty={isFiltered ? 'No quotations match' : 'No quotations yet'}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
