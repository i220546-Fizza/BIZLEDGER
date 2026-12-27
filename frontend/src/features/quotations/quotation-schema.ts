import { z } from 'zod'
import {
  BLANK_ITEM,
  day,
  documentSchema,
  itemValues,
} from '@/features/documents/document-schema'
import type { DocumentSettings } from '@/features/settings/use-settings'
import { addDays, today } from '@/lib/dates'
import { upTo } from '@/lib/forms'
import type { Quotation } from './use-quotations'

export const quotationSchema = documentSchema
  .extend({ valid_until: day, terms: upTo(2000) })
  .refine(({ issue_date, valid_until }) => valid_until >= issue_date, {
    path: ['valid_until'],
    message: 'The valid-until date cannot be before the quotation date.',
  })

export type QuotationValues = z.input<typeof quotationSchema>
export type QuotationBody = z.output<typeof quotationSchema>

export function newQuotation(settings: DocumentSettings): QuotationValues {
  const issue_date = today()
  const days = settings.quotation_valid_days
  return {
    kind: 'sales_tax',
    customer_id: '',
    issue_date,
    valid_until: days === null ? '' : addDays(issue_date, days),
    terms: settings.quotation_terms ?? '',
    notes: '',
    prices_include_tax: settings.prices_include_tax,
    items: [BLANK_ITEM],
  }
}

export function valuesOf(quotation: Quotation): QuotationValues {
  return {
    kind: quotation.kind,
    customer_id: quotation.customer_id,
    issue_date: quotation.issue_date,
    valid_until: quotation.valid_until,
    terms: quotation.terms ?? '',
    notes: quotation.notes ?? '',
    prices_include_tax: quotation.prices_include_tax,
    items: itemValues(quotation.items),
  }
}
