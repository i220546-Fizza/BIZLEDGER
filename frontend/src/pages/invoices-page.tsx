import { Link, useSearchParams } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Input, NativeSelect } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { InvoiceTable } from '@/features/invoices/invoice-table'
import { KINDS, STATUSES, useInvoices } from '@/features/invoices/use-invoices'
import { Pagination, SearchBox } from '@/features/records/list-controls'
import { useListParams } from '@/features/records/use-list-params'
import { errorMessage } from '@/lib/api'

// Payments arrive with a later milestone, so no invoice can have these yet.
const UNUSED = ['partially_paid', 'paid']

export function InvoicesPage() {
  return (
    <CompanyRequired title="Invoices" permission="invoices.view">
      {(company) => <InvoiceList key={company.id} company={company} />}
    </CompanyRequired>
  )
}

function InvoiceList({ company }: { company: CompanySummary }) {
  const { search, page, setFilter, setPage } = useListParams()
  const [params] = useSearchParams()
  const known = (name: string, options: object) => {
    const value = params.get(name) ?? ''
    return value in options ? value : ''
  }
  const day = (name: string) =>
    /^\d{4}-\d{2}-\d{2}$/.test(params.get(name) ?? '') ? (params.get(name) ?? '') : ''
  const filters = {
    search,
    status: known('status', STATUSES),
    kind: known('kind', KINDS),
    date_from: day('date_from'),
    date_to: day('date_to'),
  }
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
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <SearchBox
          label="Search number, PO or customer"
          value={search}
          onChange={(value) => setFilter('search', value)}
        />
        <NativeSelect
          aria-label="Status"
          className="w-auto"
          value={filters.status}
          onChange={(event) => setFilter('status', event.target.value)}
        >
          <option value="">All statuses</option>
          {Object.entries(STATUSES)
            .filter(([value]) => !UNUSED.includes(value))
            .map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Invoice type"
          className="w-auto"
          value={filters.kind}
          onChange={(event) => setFilter('kind', event.target.value)}
        >
          <option value="">All types</option>
          {Object.entries(KINDS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </NativeSelect>
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          From
          <Input
            type="date"
            className="w-auto"
            value={filters.date_from}
            onChange={(event) => setFilter('date_from', event.target.value)}
          />
        </label>
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          To
          <Input
            type="date"
            className="w-auto"
            value={filters.date_to}
            onChange={(event) => setFilter('date_to', event.target.value)}
          />
        </label>
      </div>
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
