import { z } from 'zod'
import type { DocumentSettings } from '@/features/settings/use-settings'
import { addDays, today } from '@/lib/dates'
import { decimalText, upTo } from '@/lib/forms'
import { formatQuantity } from '@/lib/money'
import type { Invoice } from './use-invoices'

const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Choose a date.')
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

export const invoiceSchema = amountsSchema
  .extend({
    customer_id: z.string().min(1, 'Choose a customer.'),
    due_date: z.union([day, z.literal('')]),
    po_number: upTo(100),
    payment_terms: upTo(200),
    notes: upTo(1000).refine((value) => value.split('\n').length <= 12, {
      message: 'Use at most 12 lines.',
    }),
  })
  .refine(({ issue_date, due_date }) => !due_date || due_date >= issue_date, {
    path: ['due_date'],
    message: 'The due date cannot be before the invoice date.',
  })

export type InvoiceValues = z.input<typeof invoiceSchema>
export type InvoiceBody = z.output<typeof invoiceSchema>

export const BLANK_ITEM: InvoiceValues['items'][number] = {
  product_id: null,
  description: '',
  quantity: '1',
  unit: '',
  unit_price: '',
  discount: '',
  tax_category: 'standard',
}

export function newInvoice(settings: DocumentSettings): InvoiceValues {
  const issue_date = today()
  return {
    kind: 'sales_tax',
    customer_id: '',
    issue_date,
    due_date: settings.due_days === null ? '' : addDays(issue_date, settings.due_days),
    po_number: '',
    payment_terms: settings.payment_terms ?? '',
    notes: '',
    prices_include_tax: settings.prices_include_tax,
    items: [BLANK_ITEM],
  }
}

export function valuesOf(invoice: Invoice): InvoiceValues {
  return {
    kind: invoice.kind,
    customer_id: invoice.customer_id,
    issue_date: invoice.issue_date,
    due_date: invoice.due_date ?? '',
    po_number: invoice.po_number ?? '',
    payment_terms: invoice.payment_terms ?? '',
    notes: invoice.notes ?? '',
    prices_include_tax: invoice.prices_include_tax,
    items: invoice.items.map((item) => ({
      product_id: item.product_id,
      description: item.description,
      quantity: formatQuantity(item.quantity).replaceAll(',', ''),
      unit: item.unit ?? '',
      unit_price: item.unit_price,
      discount: Number(item.discount) ? item.discount : '',
      tax_category: item.tax_category ?? 'standard',
    })),
  }
}
