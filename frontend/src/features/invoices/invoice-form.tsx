import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect, Textarea } from '@/components/ui/input'
import { CustomerField, PricesIncludeTax } from '@/features/documents/form-fields'
import { LineItems } from '@/features/documents/line-items'
import { LiveTotals } from '@/features/documents/live-totals'
import type { DocumentSettings } from '@/features/settings/use-settings'
import { errorMessage } from '@/lib/api'
import { addDays } from '@/lib/dates'
import {
  invoiceSchema,
  newInvoice,
  valuesOf,
  type InvoiceBody,
  type InvoiceValues,
} from './invoice-schema'
import { KINDS, useSaveInvoice, type Invoice } from './use-invoices'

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
  const form = useForm<InvoiceValues, unknown, InvoiceBody>({
    resolver: zodResolver(invoiceSchema),
    defaultValues: invoice ? valuesOf(invoice) : newInvoice(settings),
  })
  const { register, handleSubmit, setValue, getFieldState, formState } = form
  const { errors } = formState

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
          <Field label="Cash memo type">
            <NativeSelect {...register('kind')}>
              {Object.entries(KINDS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <CustomerField
            companyId={companyId}
            name={invoice?.customer_name}
            className="lg:col-span-2"
          />
          <Field label="Cash memo date" error={errors.issue_date?.message}>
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
          <PricesIncludeTax />
        </section>

        <LineItems companyId={companyId} />

        <section className="grid gap-6 rounded-lg border p-5 lg:grid-cols-2">
          <div className="space-y-4">
            <Field label="Payment terms (optional)" error={errors.payment_terms?.message}>
              <Input {...register('payment_terms')} />
            </Field>
            <Field
              label="Notes (optional)"
              hint="Printed on the cash memo."
              error={errors.notes?.message}
            >
              <Textarea {...register('notes')} />
            </Field>
          </div>
          <LiveTotals companyId={companyId} resource="invoices" />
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
    </FormProvider>
  )
}
