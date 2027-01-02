import { useState } from 'react'
import { useFieldArray, useFormContext, useWatch } from 'react-hook-form'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect, Textarea } from '@/components/ui/input'
import { TAX_CATEGORIES } from '@/features/products/use-products'
import { BLANK_ITEM, type AmountsBody, type AmountsValues } from './document-schema'
import { ProductPicker } from './pickers'

export function LineItems({ companyId }: { companyId: string }) {
  const { control, register, formState, getValues } = useFormContext<
    AmountsValues,
    unknown,
    AmountsBody
  >()
  const { fields, append, remove } = useFieldArray({ control, name: 'items' })
  const isTaxed = useWatch({ control, name: 'kind' }) === 'sales_tax'
  const [picking, setPicking] = useState(false)
  const errors = formState.errors.items

  return (
    <section aria-labelledby="items" className="rounded-lg border">
      <h2 id="items" className="border-b px-4 py-3 text-sm font-semibold">
        Items
      </h2>
      <ol className="divide-y">
        {fields.map((field, index) => {
          const name = `items.${index}` as const
          const error = errors?.[index]
          return (
            <li key={field.id} className="px-4 py-4">
              <fieldset className="grid grid-cols-2 gap-3 md:grid-cols-6 lg:grid-cols-12">
                <legend className="sr-only">Item {index + 1}</legend>
                <Field
                  label="Description"
                  error={error?.description?.message}
                  className="col-span-2 md:col-span-6 lg:col-span-4"
                >
                  <Textarea rows={2} className="min-h-15" {...register(`${name}.description`)} />
                </Field>
                <Field
                  label="Quantity"
                  error={error?.quantity?.message}
                  className="md:col-span-1 lg:col-span-1"
                >
                  <Input inputMode="decimal" {...register(`${name}.quantity`)} />
                </Field>
                <Field label="Unit" error={error?.unit?.message} className="lg:col-span-1">
                  <Input placeholder="pcs" {...register(`${name}.unit`)} />
                </Field>
                <Field
                  label="Unit price"
                  error={error?.unit_price?.message}
                  className="md:col-span-2 lg:col-span-2"
                >
                  <Input
                    inputMode="decimal"
                    className="text-right"
                    {...register(`${name}.unit_price`)}
                  />
                </Field>
                <Field
                  label="Discount"
                  error={error?.discount?.message}
                  className="md:col-span-2 lg:col-span-2"
                >
                  <Input
                    inputMode="decimal"
                    placeholder="0.00"
                    className="text-right"
                    {...register(`${name}.discount`)}
                  />
                </Field>
                {isTaxed && (
                  <Field label="Sales tax" className="col-span-2 md:col-span-2 lg:col-span-2">
                    <NativeSelect {...register(`${name}.tax_category`)}>
                      {Object.entries(TAX_CATEGORIES).map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </NativeSelect>
                  </Field>
                )}
              </fieldset>
              {fields.length > 1 && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="mt-2 -ml-3 text-muted-foreground"
                  aria-label={`Remove item ${index + 1}`}
                  onClick={() => remove(index)}
                >
                  Remove item
                </Button>
              )}
            </li>
          )
        })}
      </ol>
      <div className="flex flex-wrap gap-2 border-t px-4 py-3">
        <Button variant="outline" size="sm" onClick={() => setPicking(true)}>
          Add from products
        </Button>
        <Button variant="outline" size="sm" onClick={() => append(BLANK_ITEM)}>
          Add blank item
        </Button>
      </div>
      <ProductPicker
        companyId={companyId}
        open={picking}
        onClose={() => setPicking(false)}
        onPick={(product) => {
          const item = {
            ...BLANK_ITEM,
            product_id: product.id,
            description: product.description
              ? `${product.name}\n${product.description}`.slice(0, 1000)
              : product.name,
            unit: product.unit ?? '',
            unit_price: product.default_price ?? '',
            tax_category: product.tax_category,
          }
          // The first product takes the place of the empty line a new document starts with.
          const [first] = getValues('items')
          const isUntouched = fields.length === 1 && !first.description && !first.unit_price
          if (isUntouched) remove(0)
          append(item)
          setPicking(false)
        }}
      />
    </section>
  )
}
