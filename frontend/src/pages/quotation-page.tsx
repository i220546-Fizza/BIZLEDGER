import { Link, useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { DocumentButtons } from '@/features/documents/document-buttons'
import { DocumentHistory, PageSection } from '@/features/documents/document-history'
import { DocumentView } from '@/features/documents/document-view'
import { EmailButton } from '@/features/emails/email-button'
import { DocumentEmails } from '@/features/emails/email-list'
import { QuotationActions } from '@/features/quotations/quotation-actions'
import { QuotationBadge } from '@/features/quotations/quotation-badge'
import { useQuotation, type Quotation } from '@/features/quotations/use-quotations'
import { DOCUMENTS, nameOf } from '@/features/invoices/use-invoices'
import { errorMessage } from '@/lib/api'
import { formatDay } from '@/lib/dates'

export function QuotationPage() {
  const { quotationId = '' } = useParams()
  return (
    <CompanyRequired title="Quotation" permission="quotations.view">
      {(company) => (
        <>
          <BackLink to="/quotations">Quotations</BackLink>
          <QuotationDetails key={quotationId} company={company} quotationId={quotationId} />
        </>
      )}
    </CompanyRequired>
  )
}

function QuotationDetails({
  company,
  quotationId,
}: {
  company: CompanySummary
  quotationId: string
}) {
  const { data: quotation, error, isPending } = useQuotation(company.id, quotationId)

  if (isPending) return <Skeleton className="h-96" role="status" aria-label="Loading quotation" />
  if (error) {
    return (
      <>
        <PageHeader title="Quotation" description={company.name} />
        <Notice tone="problem">{errorMessage(error)}</Notice>
      </>
    )
  }
  return (
    <div className="max-w-5xl">
      <PageHeader
        title={quotation.number ?? 'Draft quotation'}
        description={`Quotation, ${company.name}`}
        action={
          <DocumentButtons
            path={`/companies/${company.id}/quotations/${quotation.id}/pdf`}
            fileName={quotation.number ?? 'draft-quotation'}
          />
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-3">
        <QuotationBadge status={quotation.status} />
        <div className="flex flex-wrap gap-2">
          {quotation.is_final && can(company, 'emails.send') && (
            <EmailButton companyId={company.id} document={{ type: 'quotation', id: quotation.id }} />
          )}
          <QuotationActions company={company} quotation={quotation} />
        </div>
      </div>
      <Messages company={company} quotation={quotation} />
      <DocumentView
        content={quotation}
        facts={[
          ['Quotation date', formatDay(quotation.issue_date)],
          ['Valid until', formatDay(quotation.valid_until)],
          ['Accepted on', quotation.accepted_on && formatDay(quotation.accepted_on)],
          ["Customer's PO", quotation.po_number],
        ]}
      />
      {quotation.terms && (
        <PageSection title="Terms and conditions">
          <p className="text-sm whitespace-pre-line">{quotation.terms}</p>
        </PageSection>
      )}
      {quotation.is_final && can(company, 'emails.send') && (
        <DocumentEmails companyId={company.id} documentId={quotation.id} />
      )}
      <DocumentHistory companyId={company.id} resource="quotations" id={quotation.id} />
    </div>
  )
}

function Messages({ company, quotation }: { company: CompanySummary; quotation: Quotation }) {
  const { invoice, reject_reason } = quotation
  const invoiceName = invoice?.number ?? `a draft ${nameOf(quotation.kind)}`
  return (
    <>
      {quotation.status === 'expired' && (
        <Notice>
          This quotation expired after {formatDay(quotation.valid_until)}. Duplicate it to make a new
          offer.
        </Notice>
      )}
      {reject_reason && <Notice>Rejected. Reason: {reject_reason}</Notice>}
      {invoice && (
        <Notice>
          Converted to{' '}
          {can(company, 'invoices.view') ? (
            <Link
              to={`${DOCUMENTS[quotation.kind].path}/${invoice.id}`}
              className="font-medium underline underline-offset-2"
            >
              {invoiceName}
            </Link>
          ) : (
            invoiceName
          )}
          .
        </Notice>
      )}
    </>
  )
}
