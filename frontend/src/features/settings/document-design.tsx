import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { upTo } from '@/lib/forms'
import { SettingsSection } from './settings-section'
import { useSaveDocumentSettings, type DocumentSettings } from './use-settings'

const schema = z.object({
  accent_color: z.string(),
  show_side_strip: z.boolean(),
  show_amount_in_words: z.boolean(),
  invoice_note: upTo(500).refine((value) => value.split('\n').length <= 12, {
    message: 'Use at most 12 lines.',
  }),
  prices_include_tax: z.boolean(),
  payment_terms: upTo(200),
  due_days: z
    .string()
    .trim()
    .refine((value) => /^\d*$/.test(value) && Number(value) <= 365, {
      message: 'Enter 0 to 365 days, or leave it blank.',
    }),
})
type Values = z.infer<typeof schema>

const valuesOf = (settings: DocumentSettings): Values => ({
  ...settings,
  invoice_note: settings.invoice_note ?? '',
  payment_terms: settings.payment_terms ?? '',
  due_days: settings.due_days === null ? '' : String(settings.due_days),
})

export function DocumentDesign({
  companyId,
  settings,
  editable,
}: {
  companyId: string
  settings: DocumentSettings
  editable: boolean
}) {
  const save = useSaveDocumentSettings(companyId)
  const { register, handleSubmit, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: valuesOf(settings),
  })
  const { errors, isDirty } = formState

  const submit = handleSubmit((values) =>
    save.mutate(
      { ...values, due_days: values.due_days === '' ? null : Number(values.due_days) },
      { onSuccess: (saved) => reset(valuesOf(saved)) },
    ),
  )
  const checkbox = (name: 'show_side_strip' | 'show_amount_in_words' | 'prices_include_tax') => (
    <input type="checkbox" className="size-4 accent-primary" {...register(name)} />
  )

  return (
    <SettingsSection
      title="Invoice design and defaults"
      description="The logo, address and tax numbers come from the company's details. Approved invoices keep the design they were approved with."
    >
      {save.error && <Notice tone="problem">{errorMessage(save.error)}</Notice>}
      {save.isSuccess && !isDirty && <Notice tone="success">Settings saved.</Notice>}
      <form onSubmit={submit} noValidate>
        <fieldset disabled={!editable} className="grid gap-4 sm:grid-cols-2">
          <Field label="Colour of the heading and lines">
            <Input type="color" className="w-20 p-1" {...register('accent_color')} />
          </Field>
          <div className="space-y-2 text-sm">
            <label className="flex items-center gap-2">
              {checkbox('show_side_strip')}
              Address in a pale strip on the right
            </label>
            <label className="flex items-center gap-2">
              {checkbox('show_amount_in_words')}
              Print the total in words
            </label>
            <label className="flex items-center gap-2">
              {checkbox('prices_include_tax')}
              New invoices use prices that include tax
            </label>
          </div>
          <Field
            label="Note on every invoice"
            hint="For example, a line about income tax deduction."
            error={errors.invoice_note?.message}
            className="sm:col-span-2"
          >
            <Textarea {...register('invoice_note')} />
          </Field>
          <Field label="Usual payment terms" error={errors.payment_terms?.message}>
            <Input {...register('payment_terms')} />
          </Field>
          <Field
            label="Usual days to pay"
            hint="Suggests the due date. Leave blank for none."
            error={errors.due_days?.message}
          >
            <Input inputMode="numeric" {...register('due_days')} />
          </Field>
        </fieldset>
        {editable && (
          <Button type="submit" className="mt-5" disabled={!isDirty || save.isPending}>
            Save settings
          </Button>
        )}
      </form>
    </SettingsSection>
  )
}
