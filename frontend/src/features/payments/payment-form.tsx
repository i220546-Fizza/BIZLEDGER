import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { FormProvider, useForm, useWatch } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect, Textarea } from '@/components/ui/input'
import { day } from '@/features/documents/document-schema'
import { CustomerField } from '@/features/documents/form-fields'
import { ApiError, errorMessage } from '@/lib/api'
import { formatDay, today } from '@/lib/dates'
import { upTo } from '@/lib/forms'
import { newId } from '@/lib/id'
import { check, fill, moneyText, type Shares, type Target } from './allocate'
import { AllocationTable } from './allocation-table'
import { METHODS, methodSchema, useOpenInvoices, useRecordPayment } from './use-payments'

const schema = z.object({
  customer_id: z.string().min(1, 'Choose a customer.'),
  amount: moneyText.refine((value) => Number(value) > 0, { message: 'Enter an amount above 0.' }),
  paid_on: day.refine((value) => value <= today(), { message: 'This date is in the future.' }),
  method: methodSchema,
  reference: upTo(100),
  notes: upTo(500),
})

/** What the form opens with. An invoice is offered first when the user came from it. */
export type Start = {
  customer?: { id: string; name: string }
  invoice?: { id: string; balance: string }
}

export function PaymentForm({ companyId, start }: { companyId: string; start: Start }) {
  const navigate = useNavigate()
  const record = useRecordPayment(companyId)
  // One id for this form: pressing the button twice cannot record two payments.
  const [requestId] = useState(newId)
  // Null while the form shares the amount out by itself.
  const [typed, setTyped] = useState<{ customerId: string; shares: Shares } | null>(null)
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      customer_id: start.customer?.id ?? '',
      amount: start.invoice?.balance ?? '',
      paid_on: today(),
      method: 'bank_transfer' as const,
      reference: '',
      notes: '',
    },
  })
  const { register, control, handleSubmit, formState } = form
  const { errors } = formState
  const [customerId, amount] = useWatch({ control, name: ['customer_id', 'amount'] })
  const open = useOpenInvoices(companyId, customerId)

  const targets: Target[] = (open.data ?? []).map((invoice) => ({
    id: invoice.id,
    number: invoice.number ?? '',
    detail: invoice.due_date
      ? `Due ${formatDay(invoice.due_date)}`
      : `Dated ${formatDay(invoice.issue_date)}`,
    available: invoice.balance,
  }))
  const cameFrom = targets.filter(({ id }) => id === start.invoice?.id)
  const shares =
    typed?.customerId === customerId
      ? typed.shares
      : fill(cameFrom.length ? cameFrom : targets, amount)
  const result = check(targets, amount, shares)

  const isSimilar = record.error instanceof ApiError && record.error.code === 'similar_payment'
  const submit = (allow_similar: boolean) =>
    handleSubmit((values) => {
      if (!result.isValid) return
      record.mutate(
        { ...values, request_id: requestId, allocations: result.allocations, allow_similar },
        { onSuccess: (payment) => void navigate(`/payments/${payment.id}`, { replace: true }) },
      )
    })

  return (
    <FormProvider {...form}>
      <form onSubmit={submit(false)} noValidate className="max-w-3xl">
        <div className="grid gap-4 sm:grid-cols-2">
          <CustomerField
            companyId={companyId}
            name={start.customer?.name}
            className="sm:col-span-2"
          />
          <Field label="Amount received" error={errors.amount?.message}>
            <Input inputMode="decimal" {...register('amount')} />
          </Field>
          <Field label="Payment date" error={errors.paid_on?.message}>
            <Input type="date" max={today()} {...register('paid_on')} />
          </Field>
          <Field label="Method">
            <NativeSelect {...register('method')}>
              {Object.entries(METHODS).map(([value, text]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field
            label="Transaction reference"
            hint="A bank reference or cheque number."
            error={errors.reference?.message}
          >
            <Input {...register('reference')} />
          </Field>
          <Field
            label="Notes"
            hint="Printed on the receipt."
            error={errors.notes?.message}
            className="sm:col-span-2"
          >
            <Textarea {...register('notes')} />
          </Field>
        </div>

        <div className="mt-8 mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">Invoices and cash memos this pays</h2>
          {targets.length > 0 && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setTyped({ customerId, shares: fill(targets, amount) })}
            >
              Use for the oldest first
            </Button>
          )}
        </div>
        {!customerId && (
          <p className="text-sm text-muted-foreground">
            Choose a customer to see what is left to pay.
          </p>
        )}
        {open.error && <Notice tone="problem">{errorMessage(open.error)}</Notice>}
        {open.data && (
          <AllocationTable
            targets={targets}
            shares={shares}
            result={result}
            onChange={(next) => setTyped({ customerId, shares: next })}
          />
        )}

        <div className="mt-6">
          {record.error && <Notice tone="problem">{errorMessage(record.error)}</Notice>}
          <div className="flex flex-wrap gap-2">
            <Button
              type="submit"
              disabled={record.isPending || !result.isValid || (customerId !== '' && !open.data)}
            >
              Record payment
            </Button>
            {isSimilar && (
              <Button variant="outline" disabled={record.isPending} onClick={submit(true)}>
                It is another payment, record it
              </Button>
            )}
          </div>
        </div>
      </form>
    </FormProvider>
  )
}
