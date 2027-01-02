import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { SettingsSection } from './settings-section'
import { useSaveSequence, useSequences, type Sequence } from './use-settings'

const LABELS = {
  sales_tax: 'Sales tax invoices',
  non_tax: 'Cash memos',
  credit_note: 'Credit notes',
  quotation: 'Quotations',
  receipt: 'Payment receipts',
}
const schema = z.object({
  prefix: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9/_-]{0,20}$/, 'Use letters, digits, / _ and -.'),
  next_number: z.string().regex(/^[1-9]\d{0,8}$/, 'Enter a whole number.'),
})

export function Numbering({ companyId }: { companyId: string }) {
  const { data, error } = useSequences(companyId)
  return (
    <SettingsSection
      title="Document numbers"
      description="Numbers are given in order when an invoice or cash memo is approved, a quotation is issued or a payment is recorded. To continue from your paper documents, set the next number here."
    >
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      <div className="space-y-5">
        {data?.map((sequence) => (
          <SequenceForm
            key={`${sequence.kind}-${sequence.prefix}-${sequence.next_number}`}
            companyId={companyId}
            sequence={sequence}
          />
        ))}
      </div>
    </SettingsSection>
  )
}

function SequenceForm({ companyId, sequence }: { companyId: string; sequence: Sequence }) {
  const save = useSaveSequence(companyId, sequence.kind)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { prefix: sequence.prefix, next_number: String(sequence.next_number) },
  })
  const { errors, isDirty } = formState
  const label = LABELS[sequence.kind]
  return (
    <form
      aria-label={label}
      noValidate
      onSubmit={handleSubmit((values) =>
        save.mutate({ ...values, next_number: Number(values.next_number) }),
      )}
    >
      {save.error && <Notice tone="problem">{errorMessage(save.error)}</Notice>}
      <div className="grid gap-3 sm:grid-cols-4">
        <p className="self-start text-sm font-medium sm:mt-8">{label}</p>
        <Field label="Prefix" error={errors.prefix?.message}>
          <Input {...register('prefix')} />
        </Field>
        <Field label="Next number" error={errors.next_number?.message}>
          <Input inputMode="numeric" {...register('next_number')} />
        </Field>
        <Button
          type="submit"
          variant="outline"
          className="self-start sm:mt-6.5"
          disabled={!isDirty || save.isPending}
        >
          Save
        </Button>
      </div>
    </form>
  )
}
