import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { onlyChanged, optionalEmail, upTo } from '@/lib/forms'
import { useSaveCustomer, type Customer } from './use-customers'

const schema = z.object({
  name: upTo(200).min(1, 'Enter the customer name.'),
  business_name: upTo(200),
  contact_person: upTo(200),
  email: optionalEmail,
  phone: upTo(50),
  billing_address: upTo(1000),
  shipping_address: upTo(1000),
  ntn: upTo(50),
  strn: upTo(50),
  notes: upTo(2000),
})
type Values = z.infer<typeof schema>

function valuesOf(customer?: Customer): Values {
  return {
    name: customer?.name ?? '',
    business_name: customer?.business_name ?? '',
    contact_person: customer?.contact_person ?? '',
    email: customer?.email ?? '',
    phone: customer?.phone ?? '',
    billing_address: customer?.billing_address ?? '',
    shipping_address: customer?.shipping_address ?? '',
    ntn: customer?.ntn ?? '',
    strn: customer?.strn ?? '',
    notes: customer?.notes ?? '',
  }
}

export function CustomerForm({
  companyId,
  customer,
  editable,
  onCreated,
}: {
  companyId: string
  customer?: Customer
  editable: boolean
  onCreated?: (customer: Customer) => void
}) {
  const save = useSaveCustomer(companyId, customer?.id)
  const { register, handleSubmit, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: valuesOf(customer),
  })
  const { errors, isDirty, dirtyFields } = formState

  const submit = handleSubmit(async (values) => {
    try {
      const saved = await save.mutateAsync(customer ? onlyChanged(values, dirtyFields) : values)
      reset(valuesOf(saved))
      onCreated?.(saved)
    } catch {
      // Shown below from save.error.
    }
  })

  return (
    <form onSubmit={submit} noValidate className="max-w-3xl rounded-lg border p-5">
      {save.error && <Notice tone="problem">{errorMessage(save.error)}</Notice>}
      {save.isSuccess && !isDirty && <Notice tone="success">Customer saved.</Notice>}
      <fieldset disabled={!editable} className="grid gap-4 sm:grid-cols-2">
        <Field label="Customer name" error={errors.name?.message}>
          <Input {...register('name')} />
        </Field>
        <Field label="Business name" error={errors.business_name?.message}>
          <Input {...register('business_name')} />
        </Field>
        <Field label="Contact person" error={errors.contact_person?.message}>
          <Input {...register('contact_person')} />
        </Field>
        <Field label="Phone" error={errors.phone?.message}>
          <Input {...register('phone')} />
        </Field>
        <Field label="Email" error={errors.email?.message} className="sm:col-span-2">
          <Input type="email" {...register('email')} />
        </Field>
        <Field label="Billing address" error={errors.billing_address?.message}>
          <Textarea {...register('billing_address')} />
        </Field>
        <Field
          label="Shipping address"
          hint="Leave blank if it is the same as the billing address."
          error={errors.shipping_address?.message}
        >
          <Textarea {...register('shipping_address')} />
        </Field>
        <Field label="NTN or CNIC" hint="A person without an NTN: enter the CNIC." error={errors.ntn?.message}>
          <Input {...register('ntn')} />
        </Field>
        <Field label="STRN" hint="Sales tax registration number" error={errors.strn?.message}>
          <Input {...register('strn')} />
        </Field>
        <Field
          label="Notes"
          hint="For your team. Not printed on documents."
          error={errors.notes?.message}
          className="sm:col-span-2"
        >
          <Textarea {...register('notes')} />
        </Field>
      </fieldset>
      {editable && (
        <div className="mt-5 flex gap-2">
          <Button type="submit" disabled={!isDirty || save.isPending}>
            {customer ? 'Save customer' : 'Add customer'}
          </Button>
          {customer && isDirty && (
            <Button variant="ghost" onClick={() => reset()}>
              Undo changes
            </Button>
          )}
        </div>
      )}
    </form>
  )
}
