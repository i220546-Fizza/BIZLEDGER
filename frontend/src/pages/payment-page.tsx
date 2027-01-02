import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { ConfirmDialog } from '@/features/documents/confirm-dialog'
import { DocumentButtons } from '@/features/documents/document-buttons'
import { DocumentHistory, PageSection } from '@/features/documents/document-history'
import { EmailButton } from '@/features/emails/email-button'
import { DocumentEmails } from '@/features/emails/email-list'
import { ChangeAllocations } from '@/features/payments/change-allocations'
import {
  METHODS,
  useChangePayment,
  usePayment,
  type Payment,
} from '@/features/payments/use-payments'
import { errorMessage } from '@/lib/api'
import { formatDay } from '@/lib/dates'
import { formatMoney, isZero } from '@/lib/money'

const linkClass = 'font-medium text-primary underline-offset-2 hover:underline'

export function PaymentPage() {
  const { paymentId = '' } = useParams()
  return (
    <CompanyRequired title="Payment" permission="payments.view">
      {(company) => (
        <>
          <BackLink to="/payments">Payments</BackLink>
          <PaymentDetails key={paymentId} company={company} paymentId={paymentId} />
        </>
      )}
    </CompanyRequired>
  )
}

function PaymentDetails({ company, paymentId }: { company: CompanySummary; paymentId: string }) {
  const { data: payment, error, isPending } = usePayment(company.id, paymentId)
  const [editing, setEditing] = useState(false)

  if (isPending) return <Skeleton className="h-96" role="status" aria-label="Loading payment" />
  if (error) {
    return (
      <>
        <PageHeader title="Payment" description={company.name} />
        <Notice tone="problem">{errorMessage(error)}</Notice>
      </>
    )
  }
  const maySend = can(company, 'emails.send')
  const mayManage = can(company, 'payments.manage') && !payment.is_void
  return (
    <div className="max-w-5xl">
      <PageHeader
        title={payment.number}
        description={`Payment receipt, ${company.name}`}
        action={
          <DocumentButtons
            path={`/companies/${company.id}/payments/${payment.id}/receipt`}
            fileName={payment.number}
          />
        }
      />
      {payment.void_reason && <Notice>Voided. Reason: {payment.void_reason}</Notice>}
      <div className="mb-6 flex flex-wrap gap-2">
        {maySend && !payment.is_void && (
          <EmailButton companyId={company.id} document={{ type: 'receipt', id: payment.id }} main />
        )}
        {mayManage && (
          <>
            <Button variant="outline" disabled={editing} onClick={() => setEditing(true)}>
              Change what it pays
            </Button>
            <VoidButton companyId={company.id} payment={payment} />
          </>
        )}
      </div>
      <Facts payment={payment} mayOpenCustomer={can(company, 'customers.view')} />
      <PageSection title="Invoices and cash memos this pays">
        {editing ? (
          <ChangeAllocations
            companyId={company.id}
            payment={payment}
            onClose={() => setEditing(false)}
          />
        ) : (
          <Allocations payment={payment} />
        )}
      </PageSection>
      {maySend && <DocumentEmails companyId={company.id} documentId={payment.id} />}
      <DocumentHistory companyId={company.id} resource="payments" id={payment.id} />
    </div>
  )
}

function Facts({ payment, mayOpenCustomer }: { payment: Payment; mayOpenCustomer: boolean }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-8 gap-y-2 rounded-lg border p-5 text-sm">
      <dt className="text-muted-foreground">Received from</dt>
      <dd>
        {mayOpenCustomer ? (
          <Link to={`/customers/${payment.customer_id}`} className={linkClass}>
            {payment.customer_name}
          </Link>
        ) : (
          payment.customer_name
        )}
      </dd>
      <dt className="text-muted-foreground">Amount</dt>
      <dd className="font-semibold tabular-nums">{formatMoney(payment.amount)}</dd>
      <dt className="text-muted-foreground">Payment date</dt>
      <dd>{formatDay(payment.paid_on)}</dd>
      <dt className="text-muted-foreground">Method</dt>
      <dd>{METHODS[payment.method]}</dd>
      {payment.reference && (
        <>
          <dt className="text-muted-foreground">Reference</dt>
          <dd className="break-all">{payment.reference}</dd>
        </>
      )}
      {payment.notes && (
        <>
          <dt className="text-muted-foreground">Notes</dt>
          <dd className="whitespace-pre-line">{payment.notes}</dd>
        </>
      )}
    </dl>
  )
}

function Allocations({ payment }: { payment: Payment }) {
  return (
    <ul className="divide-y rounded-lg border text-sm">
      {payment.allocations.map((row) => (
        <li key={row.invoice_id} className="flex justify-between gap-4 px-4 py-3">
          <span>
            <Link to={`/invoices/${row.invoice_id}`} className={linkClass}>
              {row.invoice_number}
            </Link>{' '}
            <span className="text-muted-foreground">of {formatMoney(row.invoice_total)}</span>
          </span>
          <span className="tabular-nums">{formatMoney(row.amount)}</span>
        </li>
      ))}
      {!isZero(payment.unapplied) && (
        <li className="flex justify-between gap-4 px-4 py-3">
          <span>On the customer's account</span>
          <span className="tabular-nums">{formatMoney(payment.unapplied)}</span>
        </li>
      )}
      {payment.is_void && (
        <li className="px-4 py-3 text-muted-foreground">
          None. A voided payment settles nothing.
        </li>
      )}
    </ul>
  )
}

function VoidButton({ companyId, payment }: { companyId: string; payment: Payment }) {
  const change = useChangePayment(companyId, payment)
  const [asking, setAsking] = useState(false)
  return (
    <>
      <Button
        variant="outline"
        onClick={() => {
          change.reset()
          setAsking(true)
        }}
      >
        Void payment
      </Button>
      {asking && (
        <ConfirmDialog
          title="Void this payment?"
          description="Use this for a payment recorded by mistake. It stays on record with its number, and what it paid is unpaid again. This cannot be undone."
          confirm="Void payment"
          asksReason
          error={change.error ? errorMessage(change.error) : undefined}
          busy={change.isPending}
          onClose={() => setAsking(false)}
          onConfirm={(reason) =>
            change.mutate({ action: 'void', reason }, { onSuccess: () => setAsking(false) })
          }
        />
      )}
    </>
  )
}
