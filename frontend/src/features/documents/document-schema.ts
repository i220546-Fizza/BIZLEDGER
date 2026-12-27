import { z } from 'zod'
import { decimalText, upTo } from '@/lib/forms'
import { formatQuantity } from '@/lib/money'
import type { Line } from './use-documents'

export const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Choose a date.')
const amount = (message: string) => decimalText(2, message)

const itemSchema = z.object({
  product_id: z.string().nullable(),
  description: upTo(1000).min(1, 'Describe the item.'),
  quantity: decimalText(3, 'Enter a quantity.').refine((value) => Number(value) > 0, {
    message: 'Enter a quantity above 0.',
  }),
  unit: upTo(30),
  unit_price: amount('Enter a price.'),
  discount: z
    .string()
    .transform((value) => value || '0')
    .pipe(amount('Enter an amount.')),
  tax_category: z.enum(['standard', 'reduced', 'zero_rated', 'exempt']),
})

/** What the totals depend on. */
export const amountsSchema = z.object({
  kind: z.enum(['sales_tax', 'non_tax']),
  issue_date: day,
  prices_include_tax: z.boolean(),
  items: z.array(itemSchema).min(1, 'Add at least one item.').max(200),
})

export const documentSchema = amountsSchema.extend({
  customer_id: z.string().min(1, 'Choose a customer.'),
  notes: upTo(1000).refine((value) => value.split('\n').length <= 12, {
    message: 'Use at most 12 lines.',
  }),
})

export type AmountsValues = z.input<typeof amountsSchema>
export type AmountsBody = z.output<typeof amountsSchema>
type ItemValues = AmountsValues['items'][number]

export const BLANK_ITEM: ItemValues = {
  product_id: null,
  description: '',
  quantity: '1',
  unit: '',
  unit_price: '',
  discount: '',
  tax_category: 'standard',
}

export function itemValues(items: Line[]): ItemValues[] {
  return items.map((item) => ({
    product_id: item.product_id,
    description: item.description,
    quantity: formatQuantity(item.quantity).replaceAll(',', ''),
    unit: item.unit ?? '',
    unit_price: item.unit_price,
    discount: Number(item.discount) ? item.discount : '',
    tax_category: item.tax_category ?? 'standard',
  }))
}
