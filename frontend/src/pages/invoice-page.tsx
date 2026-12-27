import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { ActivityTable } from '@/features/activity/activity-table'
import { CompanyRequired } from '@/features/companies/company-required'
import type { CompanySummary } from '@/features/companies/use-companies'
import { DocumentButtons } from '@/features/invoices/document-buttons'
import { InvoiceActions } from '@/features/invoices/invoice-actions'
import { InvoiceContent } from '@/features/invoices/invoice-content'
import { StatusBadge } from '@/features/invoices/status-badge'
import {
  KINDS,
  useInvoice,
  useInvoiceHistory,
  type Invoice,
} from '@/features/invoices/use-invoices'
import { errorMessage } from '@/lib/api'
import { formatDay } from '@/lib/dates'
import { formatMoney } from '@/lib/money'

export function InvoicePage() {
  const { invoiceId = '' } = useParams()
  return (
    <CompanyRequired title="Invoice" permission="invoices.view">
      {(company) => (
        <>
          <BackLink to="/invoices">Invoices</BackLink>
          <InvoiceDetails key={invoiceId} company={company} invoiceId={invoiceId} />
        </>
      )}
    </CompanyRequired>
  )
}

function InvoiceDetails({ company, invoiceId }: { company: CompanySummary; invoiceId: string }) {
  const { data: invoice, error, isPending } = useInvoice(company.id, invoiceId)

  if (isPending) return <Skeleton className="h-96" role="status" aria-label="Loading invoice" />
  if (error) {
    return (
      <>
        <PageHeader title="Invoice" description={company.name} />
        <Notice tone="problem">{errorMessage(error)}</Notice>
      </>
    )
  }
  const path = `/companies/${company.id}`
  return (
    <div className="max-w-5xl">
      <PageHeader
        title={invoice.number ?? 'Draft invoice'}
        description={`${KINDS[invoice.kind]}, ${company.name}`}
        action={
          <DocumentButtons
            path={`${path}/invoices/${invoice.id}/pdf`}
            fileName={invoice.number ?? 'draft-invoice'}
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
        <Section title="Credit notes">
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
        </Section>
      )}
      <History companyId={company.id} invoiceId={invoice.id} />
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
      {invoice.corrects && (
        <Notice>
          This invoice replaces {link(invoice.corrects.id, invoice.corrects.number ?? 'a draft')}.
        </Notice>
      )}
      {invoice.corrected_by.map(({ id, number }) => (
        <Notice key={id}>
          This invoice was credited and replaced by {link(id, number ?? 'a new draft')}.
        </Notice>
      ))}
    </>
  )
}

function History({ companyId, invoiceId }: { companyId: string; invoiceId: string }) {
  const { data, error } = useInvoiceHistory(companyId, invoiceId)
  return (
    <Section title="History">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && <ActivityTable entries={data.entries} />}
    </Section>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="mt-8">
      <h2 className="mb-3 text-base font-semibold">{title}</h2>
      {children}
    </section>
  )
}
