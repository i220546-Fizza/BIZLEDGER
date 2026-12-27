import { useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import type { CompanySummary } from '@/features/companies/use-companies'
import { QuotationForm } from '@/features/quotations/quotation-form'
import { useQuotation } from '@/features/quotations/use-quotations'
import { useDocumentSettings } from '@/features/settings/use-settings'
import { errorMessage } from '@/lib/api'

/** The form for a new quotation, or for a draft when the address has an id. */
export function QuotationEditPage() {
  const { quotationId } = useParams()
  return (
    <CompanyRequired
      title={quotationId ? 'Edit draft' : 'New quotation'}
      permission="quotations.manage"
    >
      {(company) =>
        quotationId ? (
          <EditDraft key={quotationId} company={company} quotationId={quotationId} />
        ) : (
          <NewQuotation key={company.id} company={company} />
        )
      }
    </CompanyRequired>
  )
}

function NewQuotation({ company }: { company: CompanySummary }) {
  const { data: settings, error } = useDocumentSettings(company.id)
  return (
    <>
      <BackLink to="/quotations">Quotations</BackLink>
      <PageHeader title="New quotation" description={`For ${company.name}`} />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {settings && <QuotationForm companyId={company.id} settings={settings} />}
      {!settings && !error && <Loading />}
    </>
  )
}

function EditDraft({ company, quotationId }: { company: CompanySummary; quotationId: string }) {
  const settings = useDocumentSettings(company.id)
  const { data: quotation, error: quotationError } = useQuotation(company.id, quotationId)
  const error = quotationError ?? settings.error
  return (
    <>
      <BackLink to={`/quotations/${quotationId}`}>Back to the quotation</BackLink>
      <PageHeader title="Edit draft" description={company.name} />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {quotation && quotation.status !== 'draft' && (
        <Notice tone="problem">Only a draft can be edited.</Notice>
      )}
      {quotation?.status === 'draft' && settings.data && (
        <QuotationForm companyId={company.id} settings={settings.data} quotation={quotation} />
      )}
      {!error && !(quotation && settings.data) && <Loading />}
    </>
  )
}

function Loading() {
  return <Skeleton className="h-96" role="status" aria-label="Loading quotation" />
}
