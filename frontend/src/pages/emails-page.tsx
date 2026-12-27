import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { NativeSelect } from '@/components/ui/input'
import { CompanyRequired } from '@/features/companies/company-required'
import type { CompanySummary } from '@/features/companies/use-companies'
import { useDocumentFilters } from '@/features/documents/use-document-filters'
import { EmailTable } from '@/features/emails/email-list'
import { STATUSES, useEmails } from '@/features/emails/use-emails'
import { Pagination, SearchBox } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'

export function EmailsPage() {
  return (
    <CompanyRequired title="Emails" permission="emails.send">
      {(company) => <EmailLog key={company.id} company={company} />}
    </CompanyRequired>
  )
}

function EmailLog({ company }: { company: CompanySummary }) {
  const { filters, page, setFilter, setPage } = useDocumentFilters(STATUSES)
  const { search, status } = filters
  const { data, error, isPending } = useEmails(company.id, { search, status, page })
  return (
    <>
      <PageHeader title="Emails" description={`Sent to customers of ${company.name}`} />
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <SearchBox
          label="Search number, address or subject"
          value={search}
          onChange={(value) => setFilter('search', value)}
        />
        <NativeSelect
          aria-label="Result"
          className="w-auto"
          value={status}
          onChange={(event) => setFilter('status', event.target.value)}
        >
          <option value="">All results</option>
          {Object.entries(STATUSES).map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </NativeSelect>
      </div>
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading emails" />}
      {data && (
        <>
          <EmailTable
            companyId={company.id}
            emails={data.items}
            empty={search || status ? 'No emails match' : 'No emails yet'}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
