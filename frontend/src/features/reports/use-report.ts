import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { api } from '@/lib/api'

/** The server's names, in the order they are offered. */
export const REPORTS = {
  'daily-sales': 'Daily sales',
  'monthly-sales': 'Monthly sales',
  'annual-sales': 'Annual sales',
  'customer-sales': 'Sales by customer',
  'company-sales': 'Sales by company',
  tax: 'Sales tax',
  payments: 'Payments received',
  'paid-invoices': 'Paid invoices and cash memos',
  'unpaid-invoices': 'Unpaid invoices and cash memos',
  'overdue-invoices': 'Overdue invoices and cash memos',
  receivables: 'Outstanding receivables',
  'quotation-conversion': 'Quotation conversion',
} as const

const cell = z.union([z.string(), z.number()]).nullable()
const reportSchema = z.object({
  title: z.string(),
  subject: z.string(),
  columns: z.array(
    z.object({
      label: z.string(),
      kind: z.enum(['text', 'date', 'month', 'year', 'count', 'money', 'percent']),
    }),
  ),
  rows: z.array(
    z.object({
      cells: z.array(cell),
      record: z
        .object({ type: z.enum(['invoice', 'payment', 'customer']), id: z.uuid() })
        .nullable(),
    }),
  ),
  totals: z.array(cell).nullable(),
  note: z.string(),
})

export type Report = z.infer<typeof reportSchema>
export type Column = Report['columns'][number]
export type Cell = z.infer<typeof cell>

export function useReport(path: string) {
  return useQuery({
    queryKey: ['report', path],
    queryFn: ({ signal }) => api(path, reportSchema, { signal }),
    // Keep the old rows while only the dates change.
    placeholderData: (previous, query) =>
      query && sameReport(String(query.queryKey[1]), path) ? previous : undefined,
  })
}

const sameReport = (one: string, other: string) => one.split('?')[0] === other.split('?')[0]
