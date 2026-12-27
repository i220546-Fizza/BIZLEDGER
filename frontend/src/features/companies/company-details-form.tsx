import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { can, useUpdateCompany, type Company } from './use-companies'

const upTo = (length: number) => z.string().trim().max(length, `Use at most ${length} characters.`)

const schema = z.object({
  name: upTo(200).min(1, 'Enter the company name.'),
  address: upTo(1000),
  phone: upTo(50),
  email: z.union([z.literal(''), z.email('Enter a valid email address.')]),
  ntn: upTo(50),
  strn: upTo(50),
  cnic: upTo(50),
  bank_details: upTo(1000),
})
type Values = z.infer<typeof schema>

function valuesOf(company: Company): Values {
  return {
    name: company.name,
    address: company.address ?? '',
    phone: company.phone ?? '',
    email: company.email ?? '',
    ntn: company.ntn ?? '',
    strn: company.strn ?? '',
    cnic: company.cnic ?? '',
    bank_details: company.bank_details ?? '',
  }
}

export function CompanyDetailsForm({ company }: { company: Company }) {
  const update = useUpdateCompany(company.id)
  const editable = can(company, 'company.edit')
  const { register, handleSubmit, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: valuesOf(company),
  })
  const { errors, isDirty, dirtyFields } = formState

  const submit = handleSubmit(async (values) => {
    // Send only what changed, so two people editing do not undo each other.
    const changed = Object.fromEntries(
      Object.entries(values).filter(([name]) => dirtyFields[name as keyof Values]),
    )
    try {
      reset(valuesOf(await update.mutateAsync(changed)))
    } catch {
      // Shown below from update.error.
    }
  })

  return (
    <form onSubmit={submit} noValidate className="rounded-lg border p-5">
      <h2 className="mb-4 text-sm font-semibold">Details</h2>
      {update.error && <Notice tone="problem">{errorMessage(update.error)}</Notice>}
      {update.isSuccess && !isDirty && <Notice tone="success">Details saved.</Notice>}
      <fieldset disabled={!editable} className="grid gap-4 sm:grid-cols-2">
        <Field label="Company name" error={errors.name?.message} className="sm:col-span-2">
          <Input {...register('name')} />
        </Field>
        <Field label="Address" error={errors.address?.message} className="sm:col-span-2">
          <Textarea {...register('address')} />
        </Field>
        <Field
          label="Phone"
          hint="Separate several numbers with a comma."
          error={errors.phone?.message}
        >
          <Input {...register('phone')} />
        </Field>
        <Field label="Email" error={errors.email?.message}>
          <Input type="email" {...register('email')} />
        </Field>
        <Field label="NTN" error={errors.ntn?.message}>
          <Input {...register('ntn')} />
        </Field>
        <Field label="STRN" hint="Sales tax registration number" error={errors.strn?.message}>
          <Input {...register('strn')} />
        </Field>
        <Field label="CNIC (optional)" error={errors.cnic?.message}>
          <Input {...register('cnic')} />
        </Field>
        <Field label="Bank details" error={errors.bank_details?.message} className="sm:col-span-2">
          <Textarea {...register('bank_details')} />
        </Field>
      </fieldset>
      {editable && (
        <div className="mt-5 flex gap-2">
          <Button type="submit" disabled={!isDirty || update.isPending}>
            Save details
          </Button>
          {isDirty && (
            <Button variant="ghost" onClick={() => reset()}>
              Undo changes
            </Button>
          )}
        </div>
      )}
    </form>
  )
}
