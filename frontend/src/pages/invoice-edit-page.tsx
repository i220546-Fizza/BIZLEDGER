import { useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import type { CompanySummary } from '@/features/companies/use-companies'
import { InvoiceForm } from '@/features/invoices/invoice-form'
import { useInvoice } from '@/features/invoices/use-invoices'
import { useDocumentSettings } from '@/features/settings/use-settings'
import { errorMessage } from '@/lib/api'

/** The form for a new invoice, or for a draft when the address has an id. */
export function InvoiceEditPage() {
  const { invoiceId } = useParams()
  return (
    <CompanyRequired
      title={invoiceId ? 'Edit draft' : 'New cash memo'}
      permission="invoices.create"
    >
      {(company) =>
        invoiceId ? (
          <EditDraft key={invoiceId} company={company} invoiceId={invoiceId} />
        ) : (
          <NewInvoice key={company.id} company={company} />
        )
      }
    </CompanyRequired>
  )
}

function NewInvoice({ company }: { company: CompanySummary }) {
  const { data: settings, error } = useDocumentSettings(company.id)
  return (
    <>
      <BackLink to="/invoices">Cash memos</BackLink>
      <PageHeader title="New cash memo" description={`For ${company.name}`} />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {settings ? <InvoiceForm companyId={company.id} settings={settings} /> : <Loading />}
    </>
  )
}

function EditDraft({ company, invoiceId }: { company: CompanySummary; invoiceId: string }) {
  const { data: settings } = useDocumentSettings(company.id)
  const { data: invoice, error } = useInvoice(company.id, invoiceId)
  return (
    <>
      <BackLink to={`/invoices/${invoiceId}`}>Back to the cash memo</BackLink>
      <PageHeader title="Edit draft" description={company.name} />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {invoice?.corrects && (
        <Notice>
          This draft replaces {invoice.corrects.number}, which has been credited. Correct what was
          wrong, then save and approve it.
        </Notice>
      )}
      {invoice && invoice.status !== 'draft' && (
        <Notice tone="problem">Only a draft can be edited.</Notice>
      )}
      {invoice?.status === 'draft' && settings && (
        <InvoiceForm companyId={company.id} settings={settings} invoice={invoice} />
      )}
      {!error && !(invoice && settings) && <Loading />}
    </>
  )
}

function Loading() {
  return <Skeleton className="h-96" role="status" aria-label="Loading cash memo" />
}
