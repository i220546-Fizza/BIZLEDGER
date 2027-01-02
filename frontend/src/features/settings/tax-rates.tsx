import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect } from '@/components/ui/input'
import { TAX_CATEGORIES } from '@/features/products/use-products'
import { errorMessage } from '@/lib/api'
import { formatDay } from '@/lib/dates'
import { decimalText } from '@/lib/forms'
import { formatQuantity } from '@/lib/money'
import { SettingsSection } from './settings-section'
import { useAddTaxRate, useDeleteTaxRate, useTaxRates } from './use-settings'

const schema = z.object({
  tax_category: z.enum(['standard', 'reduced']),
  rate: decimalText(3, 'Enter a percentage.').refine((value) => Number(value) <= 100, {
    message: 'Enter 100 or less.',
  }),
  effective_from: z.string().min(1, 'Choose a date.'),
})
const BLANK = { tax_category: 'standard' as const, rate: '', effective_from: '' }

export function TaxRates({ companyId, editable }: { companyId: string; editable: boolean }) {
  const { data: rates, error } = useTaxRates(companyId)
  const add = useAddTaxRate(companyId)
  const remove = useDeleteTaxRate(companyId)
  const { register, handleSubmit, reset, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: BLANK,
  })
  const { errors } = formState
  const problem = error ?? add.error ?? remove.error

  const submit = handleSubmit((values) => {
    remove.reset()
    add.mutate(values, { onSuccess: () => reset() })
  })

  return (
    <SettingsSection
      title="Sales tax rates"
      description="A sales tax invoice uses the rate in force on its date. Zero-rated and exempt items are always 0%. Approved invoices keep their rate."
    >
      {problem && <Notice tone="problem">{errorMessage(problem)}</Notice>}
      {rates?.length === 0 && (
        <p className="text-sm text-muted-foreground">
          No rates yet. Sales tax invoices need one. Check the current rates with your tax adviser.
        </p>
      )}
      <ul className="divide-y text-sm">
        {rates?.map((rate) => (
          <li key={rate.id} className="flex items-center gap-4 py-2.5">
            <span className="w-32">{TAX_CATEGORIES[rate.tax_category]}</span>
            <span className="w-20 font-medium tabular-nums">{formatQuantity(rate.rate)}%</span>
            <span className="text-muted-foreground">from {formatDay(rate.effective_from)}</span>
            {editable && (
              <Button
                variant="ghost"
                size="sm"
                className="ml-auto"
                disabled={remove.isPending}
                aria-label={`Delete ${TAX_CATEGORIES[rate.tax_category]} from ${formatDay(rate.effective_from)}`}
                onClick={() => {
                  add.reset()
                  remove.mutate(rate.id)
                }}
              >
                Delete
              </Button>
            )}
          </li>
        ))}
      </ul>
      {editable && (
        <form onSubmit={submit} noValidate className="mt-4 grid gap-3 border-t pt-4 sm:grid-cols-4">
          <Field label="Applies to">
            <NativeSelect {...register('tax_category')}>
              <option value="standard">{TAX_CATEGORIES.standard}</option>
              <option value="reduced">{TAX_CATEGORIES.reduced}</option>
            </NativeSelect>
          </Field>
          <Field label="Rate (%)" error={errors.rate?.message}>
            <Input inputMode="decimal" {...register('rate')} />
          </Field>
          <Field label="Starts on" error={errors.effective_from?.message}>
            <Input type="date" {...register('effective_from')} />
          </Field>
          <Button type="submit" className="self-start sm:mt-6.5" disabled={add.isPending}>
            Add rate
          </Button>
        </form>
      )}
    </SettingsSection>
  )
}
