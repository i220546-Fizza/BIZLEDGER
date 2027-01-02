import { Link, useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { DocumentButtons } from '@/features/documents/document-buttons'
import { DocumentHistory, PageSection } from '@/features/documents/document-history'
import { DocumentEmails } from '@/features/emails/email-list'
import { InvoiceActions } from '@/features/invoices/invoice-actions'
import { InvoiceContent } from '@/features/invoices/invoice-content'
import { StatusBadge } from '@/features/invoices/status-badge'
import {
  KINDS,
  useInvoice,
  type Invoice,
} from '@/features/invoices/use-invoices'
import { InvoicePayments } from '@/features/payments/payment-lists'
import { errorMessage } from '@/lib/api'
import { formatDay } from '@/lib/dates'
import { formatMoney } from '@/lib/money'

export function InvoicePage() {
  const { invoiceId = '' } = useParams()
  return (
    <CompanyRequired title="Cash memo" permission="invoices.view">
      {(company) => (
        <>
          <BackLink to="/invoices">Cash memos</BackLink>
          <InvoiceDetails key={invoiceId} company={company} invoiceId={invoiceId} />
        </>
      )}
    </CompanyRequired>
  )
}

function InvoiceDetails({ company, invoiceId }: { company: CompanySummary; invoiceId: string }) {
  const { data: invoice, error, isPending } = useInvoice(company.id, invoiceId)

  if (isPending) return <Skeleton className="h-96" role="status" aria-label="Loading cash memo" />
  if (error) {
    return (
      <>
        <PageHeader title="Cash memo" description={company.name} />
        <Notice tone="problem">{errorMessage(error)}</Notice>
      </>
    )
  }
  const path = `/companies/${company.id}`
  return (
    <div className="max-w-5xl">
      <PageHeader
        title={invoice.number ?? 'Draft cash memo'}
        description={`${KINDS[invoice.kind]}, ${company.name}`}
        action={
          <DocumentButtons
            path={`${path}/invoices/${invoice.id}/pdf`}
            fileName={invoice.number ?? 'draft-cash-memo'}
          />
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-3">
        <StatusBadge status={invoice.status} />
        <InvoiceActions company={company} invoice={invoice} />
      </div>
      <Messages company={company} invoice={invoice} />
      <InvoiceContent invoice={invoice} />
      {invoice.credit_notes.length > 0 && (
        <PageSection title="Credit notes">
          <ul className="divide-y rounded-lg border">
            {invoice.credit_notes.map((note) => (
              <li
                key={note.id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
              >
                <div>
                  <p className="font-medium">
                    {note.number}{' '}
                    <span className="font-normal text-muted-foreground">
                      {formatDay(note.issue_date)}
                    </span>
                  </p>
                  <p className="text-muted-foreground">{note.reason}</p>
                </div>
                <p className="ml-auto tabular-nums">{formatMoney(note.total)}</p>
                <DocumentButtons
                  path={`${path}/credit-notes/${note.id}/pdf`}
                  fileName={note.number}
                />
              </li>
            ))}
          </ul>
        </PageSection>
      )}
      {invoice.is_final && can(company, 'payments.view') && (
        <InvoicePayments companyId={company.id} invoiceId={invoice.id} />
      )}
      {invoice.is_final && can(company, 'emails.send') && (
        <DocumentEmails companyId={company.id} documentId={invoice.id} />
      )}
      <DocumentHistory companyId={company.id} resource="invoices" id={invoice.id} />
    </div>
  )
}

function Messages({ company, invoice }: { company: CompanySummary; invoice: Invoice }) {
  const link = (id: string, label: string) => (
    <Link to={`/invoices/${id}`} className="font-medium underline underline-offset-2">
      {label}
    </Link>
  )
  return (
    <>
      {invoice.blockers.map((text) => (
        <Notice key={text}>
          {text}{' '}
          <Link
            to={`/companies/${company.id}`}
            className="font-medium underline underline-offset-2"
          >
            Open company details
          </Link>
        </Notice>
      ))}
      {invoice.cancel_reason && <Notice>Cancelled. Reason: {invoice.cancel_reason}</Notice>}
      {invoice.quotation && (
        <Notice>
          Made from quotation{' '}
          {can(company, 'quotations.view') ? (
            <Link
              to={`/quotations/${invoice.quotation.id}`}
              className="font-medium underline underline-offset-2"
            >
              {invoice.quotation.number}
            </Link>
          ) : (
            invoice.quotation.number
          )}
          .
          {invoice.quotation.total !== invoice.total &&
            ` The quoted total was ${formatMoney(invoice.quotation.total)}, which differs from this cash memo.`}
        </Notice>
      )}
      {invoice.corrects && (
        <Notice>
          This cash memo replaces {link(invoice.corrects.id, invoice.corrects.number ?? 'a draft')}.
        </Notice>
      )}
      {invoice.corrected_by.map(({ id, number }) => (
        <Notice key={id}>
          This cash memo was credited and replaced by {link(id, number ?? 'a new draft')}.
        </Notice>
      ))}
    </>
  )
}
