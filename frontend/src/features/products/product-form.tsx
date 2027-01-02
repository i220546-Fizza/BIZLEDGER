import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect, Textarea } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { onlyChanged, upTo } from '@/lib/forms'
import {
  KINDS,
  TAX_CATEGORIES,
  useSaveProduct,
  type Category,
  type Product,
} from './use-products'

const UNITS = ['pcs', 'set', 'box', 'ream', 'sheet', 'sq ft', 'kg', 'hour', 'day', 'job']

const schema = z.object({
  kind: z.enum(['product', 'service']),
  name: upTo(200).min(1, 'Enter a name.'),
  sku: upTo(50),
  description: upTo(2000),
  category_id: z.string(),
  unit: upTo(30),
  default_price: z
    .string()
    // People paste prices such as 1,250.00.
    .transform((value) => value.replace(/[,\s]/g, ''))
    .refine((value) => /^(\d{1,12}(\.\d{1,2})?)?$/.test(value), {
      message: 'Enter an amount such as 1250 or 1250.50.',
    }),
  tax_category: z.enum(['standard', 'reduced', 'zero_rated', 'exempt']),
})
type Values = z.infer<typeof schema>

function valuesOf(product?: Product): Values {
  return {
    kind: product?.kind ?? 'product',
    name: product?.name ?? '',
    sku: product?.sku ?? '',
    description: product?.description ?? '',
    category_id: product?.category?.id ?? '',
    unit: product?.unit ?? '',
    default_price: product?.default_price ?? '',
    tax_category: product?.tax_category ?? 'standard',
  }
}

export function ProductForm({
  companyId,
  categories,
  product,
  onDone,
}: {
  companyId: string
  categories: Category[]
  product?: Product
  onDone: () => void
}) {
  const save = useSaveProduct(companyId, product?.id)
  const { register, handleSubmit, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: valuesOf(product),
  })
  const { errors, isDirty, dirtyFields } = formState

  const submit = handleSubmit((values) =>
    save.mutate(product ? onlyChanged(values, dirtyFields) : values, { onSuccess: onDone }),
  )

  return (
    <form onSubmit={submit} noValidate>
      {save.error && <Notice tone="problem">{errorMessage(save.error)}</Notice>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name" error={errors.name?.message} className="sm:col-span-2">
          <Input {...register('name')} />
        </Field>
        <Field label="Type">
          <NativeSelect {...register('kind')}>
            <Options labels={KINDS} />
          </NativeSelect>
        </Field>
        <Field label="Category">
          <NativeSelect {...register('category_id')}>
            <option value="">No category</option>
            {categories.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field
          label="Default price"
          hint="Leave blank if it is agreed for each job."
          error={errors.default_price?.message}
        >
          <Input inputMode="decimal" {...register('default_price')} />
        </Field>
        <Field label="Unit" hint="Pick one or type your own." error={errors.unit?.message}>
          <Input list="product-units" {...register('unit')} />
        </Field>
        <Field label="SKU" hint="Your own product code, if any." error={errors.sku?.message}>
          <Input {...register('sku')} />
        </Field>
        <Field label="Tax category" hint="Used on sales tax invoices. Rates are in Settings.">
          <NativeSelect {...register('tax_category')}>
            <Options labels={TAX_CATEGORIES} />
          </NativeSelect>
        </Field>
        <Field label="Description" error={errors.description?.message} className="sm:col-span-2">
          <Textarea {...register('description')} />
        </Field>
      </div>
      <datalist id="product-units">
        {UNITS.map((unit) => (
          <option key={unit} value={unit} />
        ))}
      </datalist>
      <div className="mt-5 flex flex-wrap justify-between gap-2">
        <Button type="submit" disabled={!isDirty || save.isPending}>
          {product ? 'Save product' : 'Add product'}
        </Button>
        {product && (
          <Button
            variant="outline"
            disabled={save.isPending}
            onClick={() => save.mutate({ is_active: !product.is_active }, { onSuccess: onDone })}
          >
            {product.is_active ? 'Deactivate' : 'Activate'}
          </Button>
        )}
      </div>
    </form>
  )
}

function Options({ labels }: { labels: Record<string, string> }) {
  return Object.entries(labels).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ))
}
