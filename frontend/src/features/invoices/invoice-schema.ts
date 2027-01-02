import { z } from 'zod'
import {
  BLANK_ITEM,
  day,
  documentSchema,
  itemValues,
} from '@/features/documents/document-schema'
import type { DocumentKind } from '@/features/documents/use-documents'
import type { DocumentSettings } from '@/features/settings/use-settings'
import { addDays, today } from '@/lib/dates'
import { upTo } from '@/lib/forms'
import type { Invoice } from './use-invoices'

export const invoiceSchema = documentSchema
  .extend({
    due_date: z.union([day, z.literal('')]),
    po_number: upTo(100),
    payment_terms: upTo(200),
  })
  .refine(({ issue_date, due_date }) => !due_date || due_date >= issue_date, {
    path: ['due_date'],
    message: 'The due date cannot be before the date of the document.',
  })

export type InvoiceValues = z.input<typeof invoiceSchema>
export type InvoiceBody = z.output<typeof invoiceSchema>

export function newInvoice(settings: DocumentSettings, kind: DocumentKind): InvoiceValues {
  const issue_date = today()
  // A cash memo is paid on the spot, so the usual credit terms are for invoices.
  const isCredit = kind === 'sales_tax'
  return {
    kind,
    customer_id: '',
    issue_date,
    due_date: !isCredit || settings.due_days === null ? '' : addDays(issue_date, settings.due_days),
    po_number: '',
    payment_terms: (isCredit && settings.payment_terms) || '',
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
    items: itemValues(invoice.items),
  }
}
