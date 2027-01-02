import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { decimalText } from '@/lib/forms'
import { formatQuantity } from '@/lib/money'
import { useInvoiceAction, type Invoice } from './use-invoices'

const quantitySchema = decimalText(3, 'Enter a quantity.')

export function CreditDialog({
  companyId,
  invoice,
  onClose,
}: {
  companyId: string
  invoice: Invoice
  onClose: () => void
}) {
  const act = useInvoiceAction(companyId, invoice)
  const [quantities, setQuantities] = useState<Record<string, string>>({})
  const [reason, setReason] = useState('')

  const entered = invoice.items
    .map(({ id }) => ({ invoice_item_id: id, typed: quantities[id]?.trim() ?? '' }))
    .filter(({ typed }) => typed !== '')
  const isValid = entered.every(({ typed }) => quantitySchema.safeParse(typed).success)

  function submit() {
    const items = entered.map(({ invoice_item_id, typed }) => ({
      invoice_item_id,
      quantity: quantitySchema.parse(typed),
    }))
    act.mutate({ action: 'credit-notes', reason: reason.trim(), items }, { onSuccess: onClose })
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title="Issue a credit note"
      description="Enter how much of each item to credit. The amounts follow from the cash memo."
    >
      {act.error && <Notice tone="problem">{errorMessage(act.error)}</Notice>}
      <form
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
        className="space-y-4"
      >
        {invoice.items.map((item) => {
          const typed = quantities[item.id] ?? ''
          const check = quantitySchema.safeParse(typed)
          const credited = Number(item.quantity_credited) > 0
          return (
            <Field
              key={item.id}
              label={item.description.split('\n')[0]}
              hint={
                `${formatQuantity(item.quantity)} ${item.unit ?? ''} billed`.replace('  ', ' ') +
                (credited ? `, ${formatQuantity(item.quantity_credited)} already credited` : '')
              }
              error={typed.trim() && !check.success ? check.error.issues[0].message : undefined}
            >
              <Input
                inputMode="decimal"
                placeholder="0"
                value={typed}
                onChange={(event) =>
                  setQuantities({ ...quantities, [item.id]: event.target.value })
                }
              />
            </Field>
          )
        })}
        <Field label="Reason" hint="Printed on the credit note.">
          <Textarea
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Go back
          </Button>
          <Button
            type="submit"
            disabled={act.isPending || !entered.length || !isValid || !reason.trim()}
          >
            Issue credit note
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
