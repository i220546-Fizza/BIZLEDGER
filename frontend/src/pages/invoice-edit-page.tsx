import { Navigate, useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import type { CompanySummary } from '@/features/companies/use-companies'
import { InvoiceForm } from '@/features/invoices/invoice-form'
import type { DocumentKind } from '@/features/documents/use-documents'
import { DOCUMENTS, nameOf, useInvoice } from '@/features/invoices/use-invoices'
import { useDocumentSettings } from '@/features/settings/use-settings'
import { errorMessage } from '@/lib/api'

/** The form for a new invoice, or for a draft when the address has an id. */
export function InvoiceEditPage({ kind }: { kind: DocumentKind }) {
  const { invoiceId } = useParams()
  return (
    <CompanyRequired
      title={invoiceId ? 'Edit draft' : `New ${nameOf(kind)}`}
      permission="invoices.create"
    >
      {(company) =>
        invoiceId ? (
          <EditDraft key={invoiceId} company={company} invoiceId={invoiceId} kind={kind} />
        ) : (
          <NewInvoice key={company.id} company={company} kind={kind} />
        )
      }
    </CompanyRequired>
  )
}

function NewInvoice({ company, kind }: { company: CompanySummary; kind: DocumentKind }) {
  const { data: settings, error } = useDocumentSettings(company.id)
  return (
    <>
      <BackLink to={DOCUMENTS[kind].path}>{DOCUMENTS[kind].plural}</BackLink>
      <PageHeader
        title={`New ${nameOf(kind)}`}
        description={`For ${company.name}. ${DOCUMENTS[kind].about}`}
      />
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {settings ? (
        <InvoiceForm companyId={company.id} settings={settings} kind={kind} />
      ) : (
        <Loading />
      )}
    </>
  )
}

function EditDraft({
  company,
  invoiceId,
  kind,
}: {
  company: CompanySummary
  invoiceId: string
  kind: DocumentKind
}) {
  const { data: settings } = useDocumentSettings(company.id)
  const { data: invoice, error } = useInvoice(company.id, invoiceId)
  if (invoice && invoice.kind !== kind) {
    return <Navigate to={`${DOCUMENTS[invoice.kind].path}/${invoiceId}/edit`} replace />
  }
  return (
    <>
      <BackLink to={`${DOCUMENTS[kind].path}/${invoiceId}`}>{`Back to the ${nameOf(kind)}`}</BackLink>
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
        <InvoiceForm companyId={company.id} settings={settings} kind={kind} invoice={invoice} />
      )}
      {!error && !(invoice && settings) && <Loading />}
    </>
  )
}

function Loading() {
  return <Skeleton className="h-96" role="status" aria-label="Loading" />
}
