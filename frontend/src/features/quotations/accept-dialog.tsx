import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { today } from '@/lib/dates'
import { useQuotationAction, type Quotation } from './use-quotations'

/** Records that the customer said yes, when, and under which order number. */
export function AcceptDialog({
  companyId,
  quotation,
  onClose,
}: {
  companyId: string
  quotation: Quotation
  onClose: () => void
}) {
  const act = useQuotationAction(companyId, quotation)
  const latest = quotation.valid_until < today() ? quotation.valid_until : today()
  const [acceptedOn, setAcceptedOn] = useState(latest)
  const [poNumber, setPoNumber] = useState('')

  return (
    <Dialog
      open
      onClose={onClose}
      title="Record acceptance"
      description="The customer must have accepted before the quotation expired. You can enter it later."
    >
      {act.error && <Notice tone="problem">{errorMessage(act.error)}</Notice>}
      <form
        onSubmit={(event) => {
          event.preventDefault()
          act.mutate(
            { action: 'accept', accepted_on: acceptedOn, po_number: poNumber.trim() },
            { onSuccess: onClose },
          )
        }}
      >
        <div className="mb-5 space-y-4">
          <Field label="Accepted on">
            <Input
              type="date"
              required
              min={quotation.issue_date}
              max={latest}
              value={acceptedOn}
              onChange={(event) => setAcceptedOn(event.target.value)}
            />
          </Field>
          <Field label="Customer's PO number (optional)" hint="Copied to the invoice or cash memo.">
            <Input
              maxLength={100}
              value={poNumber}
              onChange={(event) => setPoNumber(event.target.value)}
            />
          </Field>
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Go back
          </Button>
          <Button type="submit" disabled={act.isPending || !acceptedOn}>
            Mark as accepted
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
