import { useState } from 'react'
import { useFormContext, useWatch } from 'react-hook-form'
import { Field } from '@/components/ui/field'
import type { AmountsValues } from './document-schema'
import { CustomerPicker } from './pickers'

type Values = AmountsValues & { customer_id: string }

/** Opens the customer list. The name is shown until another customer is chosen. */
export function CustomerField({
  companyId,
  name,
  className,
}: {
  companyId: string
  name?: string
  className?: string
}) {
  const { setValue, formState } = useFormContext<Values>()
  const [chosen, setChosen] = useState(name)
  const [picking, setPicking] = useState(false)
  return (
    <>
      <Field
        label="Customer"
        error={formState.errors.customer_id?.message}
        className={className}
      >
        <button
          type="button"
          className="h-9 w-full truncate rounded-md border border-input px-3 text-left text-sm outline-none hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/25 aria-invalid:border-destructive"
          onClick={() => setPicking(true)}
        >
          {chosen ?? <span className="text-muted-foreground">Choose a customer</span>}
        </button>
      </Field>
      <CustomerPicker
        companyId={companyId}
        open={picking}
        onClose={() => setPicking(false)}
        onPick={(customer) => {
          setChosen(customer.business_name ?? customer.name)
          setValue('customer_id', customer.id, { shouldDirty: true, shouldValidate: true })
          setPicking(false)
        }}
      />
    </>
  )
}

export function PricesIncludeTax() {
  const { register, control } = useFormContext<Values>()
  if (useWatch({ control, name: 'kind' }) !== 'sales_tax') return null
  return (
    <label className="flex items-center gap-2 text-sm sm:col-span-2 lg:col-span-3">
      <input
        type="checkbox"
        className="size-4 accent-primary"
        {...register('prices_include_tax')}
      />
      Prices already include sales tax
    </label>
  )
}
