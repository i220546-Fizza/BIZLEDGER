import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { ConfirmDialog } from '@/features/documents/confirm-dialog'
import { EmailButton } from '@/features/emails/email-button'
import { errorMessage } from '@/lib/api'
import { isZero } from '@/lib/money'
import { CreditDialog } from './credit-dialog'
import {
  DOCUMENTS,
  nameOf,
  useDeleteDraft,
  useInvoiceAction,
  type Invoice,
  type InvoiceAction,
} from './use-invoices'

type Step = {
  action: InvoiceAction | 'delete'
  label: string
  title: string
  description: string
  asksReason?: boolean
}

const stepsFor = (name: string): Record<string, Step> => ({
  approve: {
    action: 'approve',
    label: 'Approve',
    title: `Approve this ${name}?`,
    description:
      `It gets its number and can no longer be changed. Later corrections need a credit note.`,
  },
  sendBack: {
    action: 'send-back',
    label: 'Send back to draft',
    title: 'Send back to draft',
    description: `The ${name} can then be changed and submitted again.`,
    asksReason: true,
  },
  markSent: {
    action: 'mark-sent',
    label: 'Mark as sent',
    title: `Mark this ${name} as sent?`,
    description:
      `Use this after you have given the ${name} to the customer yourself. A ${name} emailed from BizLedger is marked automatically.`,
  },
  correct: {
    action: 'correct',
    label: `Correct this ${name}`,
    title: `Correct this ${name}`,
    description:
      `A credit note takes back all that is left of this ${name}, and a new draft opens with the same content for you to correct.`,
    asksReason: true,
  },
  cancel: {
    action: 'cancel',
    label: `Cancel ${name}`,
    title: `Cancel this ${name}?`,
    description: 'It stays on record with its number, marked as cancelled. This cannot be undone.',
    asksReason: true,
  },
  delete: {
    action: 'delete',
    label: 'Delete draft',
    title: 'Delete this draft?',
    description: 'The draft is removed for good.',
  },
})

/** The steps this user can take with this invoice now. The server checks each one again. */
export function InvoiceActions({
  company,
  invoice,
}: {
  company: CompanySummary
  invoice: Invoice
}) {
  const navigate = useNavigate()
  const { path } = DOCUMENTS[invoice.kind]
  const STEPS = stepsFor(nameOf(invoice.kind))
  const act = useInvoiceAction(company.id, invoice)
  const remove = useDeleteDraft(company.id, invoice.id)
  const [step, setStep] = useState<Step | null>(null)
  const [crediting, setCrediting] = useState(false)

  const mayCreate = can(company, 'invoices.create')
  const mayApprove = can(company, 'invoices.approve')
  const isDraft = invoice.status === 'draft'
  const isPending = invoice.status === 'pending_approval'
  const isIssued = invoice.is_final && invoice.status !== 'cancelled'
  const isOpen = isIssued && !isZero(invoice.balance)
  const isUntouched = isZero(invoice.amount_credited) && isZero(invoice.amount_paid)
  const isBlocked = invoice.blockers.length > 0

  function start(next: Step) {
    act.reset()
    remove.reset()
    setStep(next)
  }

  function confirm(reason: string) {
    if (!step) return
    if (step.action === 'delete') {
      remove.mutate(undefined, { onSuccess: () => void navigate(path) })
      return
    }
    act.mutate(
      { action: step.action, ...(step.asksReason && { reason }) },
      {
        onSuccess: (result) => {
          setStep(null)
          if (step.action === 'correct') void navigate(`${path}/${result.id}/edit`)
        },
      },
    )
  }

  const button = (next: Step, main = false) => (
    <Button variant={main ? 'default' : 'outline'} onClick={() => start(next)}>
      {next.label}
    </Button>
  )
  const problem = act.error ?? remove.error

  return (
    <div>
      {!step && act.error && <Notice tone="problem">{errorMessage(act.error)}</Notice>}
      <div className="flex flex-wrap gap-2">
        {(isDraft || isPending) && mayApprove && !isBlocked && button(STEPS.approve, true)}
        {isDraft && mayCreate && (
          <>
            <Button
              variant={mayApprove ? 'outline' : 'default'}
              disabled={act.isPending}
              onClick={() => act.mutate({ action: 'submit' })}
            >
              Submit for approval
            </Button>
            <Button variant="outline" asChild>
              <Link to={`${path}/${invoice.id}/edit`}>Edit</Link>
            </Button>
          </>
        )}
        {isPending && mayApprove && button(STEPS.sendBack)}
        {isIssued && can(company, 'emails.send') && (
          <EmailButton
            companyId={company.id}
            document={{ type: 'invoice', id: invoice.id }}
            main={!invoice.was_sent}
          />
        )}
        {isOpen && can(company, 'payments.manage') && (
          <Button variant={invoice.was_sent ? 'default' : 'outline'} asChild>
            <Link to={`/payments/new?invoice=${invoice.id}`}>Record payment</Link>
          </Button>
        )}
        {(isOpen || invoice.status === 'paid') && !invoice.was_sent && mayCreate && button(STEPS.markSent)}
        {mayCreate && (
          <Button
            variant="outline"
            disabled={act.isPending}
            onClick={() =>
              act.mutate(
                { action: 'duplicate' },
                { onSuccess: (copy) => void navigate(`${path}/${copy.id}/edit`) },
              )
            }
          >
            Duplicate
          </Button>
        )}
        {isOpen && mayApprove && (
          <>
            {button(STEPS.correct)}
            <Button variant="outline" onClick={() => setCrediting(true)}>
              Issue credit note
            </Button>
            {isUntouched && button(STEPS.cancel)}
          </>
        )}
        {isDraft && mayCreate && button(STEPS.delete)}
      </div>
      {step && (
        <ConfirmDialog
          title={step.title}
          description={step.description}
          confirm={step.label}
          asksReason={step.asksReason}
          error={problem ? errorMessage(problem) : undefined}
          busy={act.isPending || remove.isPending}
          onClose={() => setStep(null)}
          onConfirm={confirm}
        />
      )}
      {crediting && (
        <CreditDialog
          companyId={company.id}
          invoice={invoice}
          onClose={() => setCrediting(false)}
        />
      )}
    </div>
  )
}
