import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { ConfirmDialog } from '@/features/documents/confirm-dialog'
import { errorMessage } from '@/lib/api'
import { DOCUMENTS, nameOf } from '@/features/invoices/use-invoices'
import { AcceptDialog } from './accept-dialog'
import {
  useConvertQuotation,
  useDeleteQuotation,
  useQuotationAction,
  type Quotation,
  type QuotationAction,
} from './use-quotations'

type Step = {
  action: QuotationAction | 'convert' | 'delete'
  label: string
  title: string
  description: string
  asksReason?: boolean
}

const stepsFor = (name: string): Record<string, Step> => ({
  issue: {
    action: 'issue',
    label: 'Issue quotation',
    title: 'Issue this quotation?',
    description:
      'It gets its number and can no longer be changed. Then email it to the customer from here, or give them the PDF yourself.',
  },
  reject: {
    action: 'reject',
    label: 'Mark as rejected',
    title: 'Mark as rejected',
    description: 'Note why the customer said no.',
    asksReason: true,
  },
  reopen: {
    action: 'reopen',
    label: 'Undo the answer',
    title: "Undo the customer's answer?",
    description: 'Use this if the answer was recorded by mistake. The history keeps both entries.',
  },
  convert: {
    action: 'convert',
    label: `Convert to ${name}`,
    title: `Convert to a ${name}?`,
    description:
      `A draft ${name} opens with the same items and notes, dated today and linked to this quotation. You can check it before it is approved.`,
  },
  delete: {
    action: 'delete',
    label: 'Delete draft',
    title: 'Delete this draft?',
    description: 'The draft is removed for good.',
  },
})

/** The steps this user can take with this quotation now. The server checks each one again. */
export function QuotationActions({
  company,
  quotation,
}: {
  company: CompanySummary
  quotation: Quotation
}) {
  const navigate = useNavigate()
  const STEPS = stepsFor(nameOf(quotation.kind))
  const act = useQuotationAction(company.id, quotation)
  const convert = useConvertQuotation(company.id, quotation)
  const remove = useDeleteQuotation(company.id, quotation.id)
  const [step, setStep] = useState<Step | null>(null)
  const [accepting, setAccepting] = useState(false)

  if (!can(company, 'quotations.manage')) return null
  const { status } = quotation
  const isWaiting = status === 'sent' || status === 'expired'

  function start(next: Step) {
    act.reset()
    convert.reset()
    remove.reset()
    setStep(next)
  }

  function confirm(reason: string) {
    if (!step) return
    if (step.action === 'delete') {
      remove.mutate(undefined, { onSuccess: () => void navigate('/quotations') })
    } else if (step.action === 'convert') {
      convert.mutate(undefined, {
        onSuccess: (invoice) => void navigate(`${DOCUMENTS[quotation.kind].path}/${invoice.id}`),
      })
    } else {
      act.mutate(
        { action: step.action, ...(step.asksReason && { reason }) },
        { onSuccess: () => setStep(null) },
      )
    }
  }

  const button = (next: Step, main = false) => (
    <Button variant={main ? 'default' : 'outline'} onClick={() => start(next)}>
      {next.label}
    </Button>
  )
  const problem = act.error ?? convert.error ?? remove.error

  return (
    <div>
      {!step && act.error && <Notice tone="problem">{errorMessage(act.error)}</Notice>}
      <div className="flex flex-wrap gap-2">
        {status === 'draft' && (
          <>
            {button(STEPS.issue, true)}
            <Button variant="outline" asChild>
              <Link to={`/quotations/${quotation.id}/edit`}>Edit</Link>
            </Button>
          </>
        )}
        {isWaiting && (
          <>
            <Button
              variant={status === 'sent' ? 'default' : 'outline'}
              onClick={() => setAccepting(true)}
            >
              Mark as accepted
            </Button>
            {button(STEPS.reject)}
          </>
        )}
        {status === 'accepted' && can(company, 'invoices.create') && button(STEPS.convert, true)}
        <Button
          variant="outline"
          disabled={act.isPending}
          onClick={() =>
            act.mutate(
              { action: 'duplicate' },
              { onSuccess: (copy) => void navigate(`/quotations/${copy.id}/edit`) },
            )
          }
        >
          Duplicate
        </Button>
        {(status === 'accepted' || status === 'rejected') && button(STEPS.reopen)}
        {status === 'draft' && button(STEPS.delete)}
      </div>
      {step && (
        <ConfirmDialog
          title={step.title}
          description={step.description}
          confirm={step.label}
          asksReason={step.asksReason}
          error={problem ? errorMessage(problem) : undefined}
          busy={act.isPending || convert.isPending || remove.isPending}
          onClose={() => setStep(null)}
          onConfirm={confirm}
        />
      )}
      {accepting && (
        <AcceptDialog
          companyId={company.id}
          quotation={quotation}
          onClose={() => setAccepting(false)}
        />
      )}
    </div>
  )
}
