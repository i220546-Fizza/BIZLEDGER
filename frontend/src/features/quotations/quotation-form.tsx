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
  newQuotation,
  quotationSchema,
  valuesOf,
  type QuotationBody,
  type QuotationValues,
} from './quotation-schema'
import { KINDS, useSaveQuotation, type Quotation } from './use-quotations'

/** Writes a new draft, or changes an existing one. */
export function QuotationForm({
  companyId,
  settings,
  quotation,
}: {
  companyId: string
  settings: DocumentSettings
  quotation?: Quotation
}) {
  const navigate = useNavigate()
  const save = useSaveQuotation(companyId, quotation?.id)
  // The version this form started from, even if the quotation is fetched again meanwhile.
  const [version] = useState(quotation?.version)
  const form = useForm<QuotationValues, unknown, QuotationBody>({
    resolver: zodResolver(quotationSchema),
    defaultValues: quotation ? valuesOf(quotation) : newQuotation(settings),
  })
  const { register, handleSubmit, setValue, getFieldState, formState } = form
  const { errors } = formState

  const submit = handleSubmit(async (values) => {
    try {
      const saved = await save.mutateAsync(version === undefined ? values : { ...values, version })
      void navigate(`/quotations/${saved.id}`)
    } catch {
      // Shown below from save.error.
    }
  })

  function suggestValidity(issueDate: string) {
    // Move the suggested date along, unless the user chose their own.
    const days = settings.quotation_valid_days
    if (!quotation && days !== null && issueDate && !getFieldState('valid_until').isTouched) {
      setValue('valid_until', addDays(issueDate, days))
    }
  }

  return (
    <FormProvider {...form}>
      <form onSubmit={submit} noValidate className="max-w-5xl space-y-6">
        <section className="grid gap-4 rounded-lg border p-5 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Prices">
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
            name={quotation?.customer_name}
            className="lg:col-span-2"
          />
          <Field label="Quotation date" error={errors.issue_date?.message}>
            <Input
              type="date"
              {...register('issue_date', {
                onChange: (event: { target: { value: string } }) =>
                  suggestValidity(event.target.value),
              })}
            />
          </Field>
          <Field label="Valid until" error={errors.valid_until?.message}>
            <Input type="date" {...register('valid_until')} />
          </Field>
          <PricesIncludeTax />
        </section>

        <LineItems companyId={companyId} />

        <section className="grid gap-6 rounded-lg border p-5 lg:grid-cols-2">
          <div className="space-y-4">
            <Field label="Terms and conditions (optional)" error={errors.terms?.message}>
              <Textarea rows={5} {...register('terms')} />
            </Field>
            <Field
              label="Notes (optional)"
              hint="Printed on the quotation, and copied to the invoice or cash memo when it is converted."
              error={errors.notes?.message}
            >
              <Textarea {...register('notes')} />
            </Field>
          </div>
          <LiveTotals companyId={companyId} resource="quotations" />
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
