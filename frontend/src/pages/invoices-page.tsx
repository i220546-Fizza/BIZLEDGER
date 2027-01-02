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
import type { DocumentKind } from '@/features/documents/use-documents'
import { DOCUMENTS, nameOf, STATUSES, useInvoices } from '@/features/invoices/use-invoices'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'

export function InvoicesPage({ kind }: { kind: DocumentKind }) {
  return (
    <CompanyRequired title={DOCUMENTS[kind].plural} permission="invoices.view">
      {(company) => <InvoiceList key={company.id} company={company} kind={kind} />}
    </CompanyRequired>
  )
}

function InvoiceList({ company, kind }: { company: CompanySummary; kind: DocumentKind }) {
  const { path, plural, about } = DOCUMENTS[kind]
  const { filters, page, setFilter, setPage } = useDocumentFilters(STATUSES)
  const { data, error, isPending } = useInvoices(company.id, { ...filters, kind, page })
  const isFiltered = Object.values(filters).some(Boolean)

  return (
    <>
      <PageHeader
        title={plural}
        description={`${company.name}. ${about}`}
        action={
          can(company, 'invoices.create') && (
            <Button asChild>
              <Link to={`${path}/new`}>New {nameOf(kind)}</Link>
            </Button>
          )
        }
      />
      <DocumentFilters
        filters={filters}
        statuses={STATUSES}
        onChange={setFilter}
      />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading" />}
      {data && (
        <>
          <InvoiceTable
            invoices={data.items}
            empty={isFiltered ? `No ${plural.toLowerCase()} match` : `No ${plural.toLowerCase()} yet`}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
