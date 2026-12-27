import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { FormProvider, useForm, useWatch } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect, Textarea } from '@/components/ui/input'
import type { DocumentSettings } from '@/features/settings/use-settings'
import { errorMessage } from '@/lib/api'
import { addDays } from '@/lib/dates'
import {
  amountsSchema,
  invoiceSchema,
  newInvoice,
  valuesOf,
  type InvoiceBody,
  type InvoiceValues,
} from './invoice-schema'
import { LineItems } from './line-items'
import { CustomerPicker } from './pickers'
import { TotalsList } from './totals-list'
import { KINDS, useCalculation, useSaveInvoice, type Invoice } from './use-invoices'

const TYPING_PAUSE_MS = 350

/** Writes a new draft, or changes an existing one. */
export function InvoiceForm({
  companyId,
  settings,
  invoice,
}: {
  companyId: string
  settings: DocumentSettings
  invoice?: Invoice
}) {
  const navigate = useNavigate()
  const save = useSaveInvoice(companyId, invoice?.id)
  // The version this form started from, even if the invoice is fetched again meanwhile.
  const [version] = useState(invoice?.version)
  const [customerName, setCustomerName] = useState(invoice?.customer_name)
  const [picking, setPicking] = useState(false)
  const form = useForm<InvoiceValues, unknown, InvoiceBody>({
    resolver: zodResolver(invoiceSchema),
    defaultValues: invoice ? valuesOf(invoice) : newInvoice(settings),
  })
  const { register, handleSubmit, setValue, getFieldState, control, formState } = form
  const { errors } = formState
  const isTaxed = useWatch({ control, name: 'kind' }) === 'sales_tax'

  const submit = handleSubmit(async (values) => {
    try {
      const saved = await save.mutateAsync(version === undefined ? values : { ...values, version })
      void navigate(`/invoices/${saved.id}`)
    } catch {
      // Shown below from save.error.
    }
  })

  return (
    <FormProvider {...form}>
      <form onSubmit={submit} noValidate className="max-w-5xl space-y-6">
        <section className="grid gap-4 rounded-lg border p-5 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Invoice type">
            <NativeSelect {...register('kind')}>
              {Object.entries(KINDS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field
            label="Customer"
            error={errors.customer_id?.message}
            className="lg:col-span-2"
          >
            <button
              type="button"
              className="h-9 w-full truncate rounded-md border border-input px-3 text-left text-sm outline-none hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/25 aria-invalid:border-destructive"
              onClick={() => setPicking(true)}
            >
              {customerName ?? <span className="text-muted-foreground">Choose a customer</span>}
            </button>
          </Field>
          <Field label="Invoice date" error={errors.issue_date?.message}>
            <Input
              type="date"
              {...register('issue_date', {
                onChange: (event: { target: { value: string } }) => {
                  // Move the suggested due date along, unless the user chose their own.
                  const suggest = !invoice && settings.due_days !== null && event.target.value
                  if (suggest && !getFieldState('due_date').isTouched) {
                    setValue('due_date', addDays(event.target.value, settings.due_days ?? 0))
                  }
                },
              })}
            />
          </Field>
          <Field label="Due date (optional)" error={errors.due_date?.message}>
            <Input type="date" {...register('due_date')} />
          </Field>
          <Field label="PO number (optional)" error={errors.po_number?.message}>
            <Input {...register('po_number')} />
          </Field>
          {isTaxed && (
            <label className="flex items-center gap-2 text-sm sm:col-span-2 lg:col-span-3">
              <input
                type="checkbox"
                className="size-4 accent-primary"
                {...register('prices_include_tax')}
              />
              Prices already include sales tax
            </label>
          )}
        </section>

        <LineItems companyId={companyId} />

        <section className="grid gap-6 rounded-lg border p-5 lg:grid-cols-2">
          <div className="space-y-4">
            <Field label="Payment terms (optional)" error={errors.payment_terms?.message}>
              <Input {...register('payment_terms')} />
            </Field>
            <Field
              label="Notes (optional)"
              hint="Printed on the invoice."
              error={errors.notes?.message}
            >
              <Textarea {...register('notes')} />
            </Field>
          </div>
          <LiveTotals companyId={companyId} />
        </section>

        {save.error && <Notice tone="problem">{errorMessage(save.error)}</Notice>}
        <div className="flex gap-2">
          <Button type="submit" disabled={save.isPending}>
            Save draft
          </Button>
          <Button variant="ghost" onClick={() => navigate(-1)}>
            Cancel
          </Button>
        </div>
      </form>
      <CustomerPicker
        companyId={companyId}
        open={picking}
        onClose={() => setPicking(false)}
        onPick={(customer) => {
          setCustomerName(customer.business_name ?? customer.name)
          setValue('customer_id', customer.id, { shouldDirty: true, shouldValidate: true })
          setPicking(false)
        }}
      />
    </FormProvider>
  )
}

/** Totals from the server, refreshed after a pause in typing. */
function LiveTotals({ companyId }: { companyId: string }) {
  const [kind, issue_date, prices_include_tax, items] = useWatch<
    InvoiceValues,
    ['kind', 'issue_date', 'prices_include_tax', 'items']
  >({ name: ['kind', 'issue_date', 'prices_include_tax', 'items'] })
  // Compared as text, so typing in an unrelated field does not start another request.
  const current = JSON.stringify({ kind, issue_date, prices_include_tax, items })
  const [settled, setSettled] = useState(current)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(current), TYPING_PAUSE_MS)
    return () => clearTimeout(timer)
  }, [current])

  const parsed = amountsSchema.safeParse(JSON.parse(settled))
  const { data, error, isPlaceholderData } = useCalculation(
    companyId,
    parsed.success ? parsed.data : null,
  )
  const isCurrent = parsed.success && settled === current && !isPlaceholderData

  return (
    <div aria-live="polite">
      {error && parsed.success && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && parsed.success && !error ? (
        <div className={isCurrent ? undefined : 'opacity-50'}>
          <TotalsList totals={data} isTaxed={kind === 'sales_tax'} />
        </div>
      ) : (
        !error && (
          <p className="text-sm text-muted-foreground lg:text-right">
            Totals appear once each item has a description, quantity and price.
          </p>
        )
      )}
    </div>
  )
}
