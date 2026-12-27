import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { entrySchema } from '@/features/activity/entry'
import { listQuery } from '@/features/records/use-list-params'
import { api, apiVoid } from '@/lib/api'

export const KINDS = { sales_tax: 'Sales tax invoice', non_tax: 'Non-tax invoice' } as const
export const STATUSES = {
  draft: 'Draft',
  pending_approval: 'Pending approval',
  approved: 'Approved',
  sent: 'Sent',
  partially_paid: 'Partially paid',
  paid: 'Paid',
  overdue: 'Overdue',
  cancelled: 'Cancelled',
} as const
export type InvoiceStatus = keyof typeof STATUSES

const kind = z.enum(['sales_tax', 'non_tax'])
const taxCategory = z.enum(['standard', 'reduced', 'zero_rated', 'exempt'])

export const invoiceSummarySchema = z.object({
  id: z.uuid(),
  kind,
  status: z.enum(Object.keys(STATUSES) as [InvoiceStatus, ...InvoiceStatus[]]),
  number: z.string().nullable(),
  customer_id: z.uuid(),
  customer_name: z.string(),
  issue_date: z.string(),
  due_date: z.string().nullable(),
  po_number: z.string().nullable(),
  total: z.string(),
  balance: z.string(),
})
const lineAmounts = {
  tax_rate: z.string(),
  net_amount: z.string(),
  tax_amount: z.string(),
  gross_amount: z.string(),
}
const totals = {
  subtotal: z.string(),
  discount_total: z.string(),
  tax_total: z.string(),
  total: z.string(),
}
const itemSchema = z.object({
  ...lineAmounts,
  id: z.uuid(),
  product_id: z.uuid().nullable(),
  description: z.string(),
  quantity: z.string(),
  unit: z.string().nullable(),
  unit_price: z.string(),
  discount: z.string(),
  tax_category: taxCategory.nullable(),
  quantity_credited: z.string(),
})
const link = z.object({ id: z.uuid(), number: z.string().nullable() })
const invoiceSchema = invoiceSummarySchema.extend({
  ...totals,
  version: z.number(),
  is_final: z.boolean(),
  was_sent: z.boolean(),
  payment_terms: z.string().nullable(),
  notes: z.string().nullable(),
  prices_include_tax: z.boolean(),
  amount_credited: z.string(),
  amount_paid: z.string(),
  buyer: z.object({
    name: z.string(),
    address: z.string().nullable(),
    ntn: z.string().nullable(),
    strn: z.string().nullable(),
  }),
  items: z.array(itemSchema),
  credit_notes: z.array(
    z.object({
      id: z.uuid(),
      number: z.string(),
      issue_date: z.string(),
      reason: z.string(),
      total: z.string(),
    }),
  ),
  corrects: link.nullable(),
  corrected_by: z.array(link),
  cancel_reason: z.string().nullable(),
  blockers: z.array(z.string()),
})
const pageSchema = z.object({ items: z.array(invoiceSummarySchema), total: z.number() })
const calculationSchema = z.object({ ...totals, items: z.array(z.object(lineAmounts)) })
const historySchema = z.object({ entries: z.array(entrySchema) })

export type InvoiceSummary = z.infer<typeof invoiceSummarySchema>
export type Invoice = z.infer<typeof invoiceSchema>
export type InvoiceItem = z.infer<typeof itemSchema>
export type Totals = Pick<Invoice, 'subtotal' | 'discount_total' | 'tax_total' | 'total'>

const base = (companyId: string) => `/companies/${companyId}/invoices`

export function useInvoices(companyId: string, filters: Record<string, string | number>) {
  return useQuery({
    queryKey: ['invoices', companyId, 'list', filters],
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      api(`${base(companyId)}?${listQuery(filters)}`, pageSchema, { signal }),
  })
}

export function useInvoice(companyId: string, invoiceId: string) {
  return useQuery({
    queryKey: ['invoices', companyId, invoiceId],
    queryFn: ({ signal }) => api(`${base(companyId)}/${invoiceId}`, invoiceSchema, { signal }),
  })
}

export function useInvoiceHistory(companyId: string, invoiceId: string) {
  return useQuery({
    queryKey: ['invoices', companyId, invoiceId, 'history'],
    queryFn: ({ signal }) =>
      api(`${base(companyId)}/${invoiceId}/history`, historySchema, { signal }),
  })
}

/** Totals worked out by the server, which does all invoice arithmetic. */
export function useCalculation(companyId: string, body: object | null) {
  return useQuery({
    queryKey: ['calculation', companyId, body],
    enabled: body !== null,
    placeholderData: keepPreviousData,
    retry: false,
    queryFn: ({ signal }) =>
      api(`${base(companyId)}/calculate`, calculationSchema, { method: 'POST', body, signal }),
  })
}

function useRefresh(companyId: string) {
  const queryClient = useQueryClient()
  return (saved?: Invoice) => {
    // Straight into the cache, so that a form opened next starts from this version.
    if (saved) queryClient.setQueryData(['invoices', companyId, saved.id], saved)
    for (const key of ['invoices', 'dashboard', 'activity', 'numbering']) {
      void queryClient.invalidateQueries({ queryKey: [key] })
    }
  }
}

/** Create a draft, or replace the content of one when invoiceId is given. */
export function useSaveInvoice(companyId: string, invoiceId?: string) {
  const refresh = useRefresh(companyId)
  return useMutation({
    mutationFn: (body: object) =>
      invoiceId
        ? api(`${base(companyId)}/${invoiceId}`, invoiceSchema, { method: 'PUT', body })
        : api(base(companyId), invoiceSchema, { method: 'POST', body }),
    onSuccess: refresh,
  })
}

export type InvoiceAction =
  | 'submit'
  | 'send-back'
  | 'approve'
  | 'mark-sent'
  | 'cancel'
  | 'duplicate'
  | 'correct'
  | 'credit-notes'

/**
 * Move an invoice along. The version says what the user was looking at, and the
 * server refuses when someone has changed the invoice since.
 */
export function useInvoiceAction(companyId: string, invoice: Invoice) {
  const refresh = useRefresh(companyId)
  return useMutation({
    mutationFn: ({ action, ...input }: { action: InvoiceAction; reason?: string; items?: object[] }) =>
      api(`${base(companyId)}/${invoice.id}/${action}`, invoiceSchema, {
        method: 'POST',
        body: action === 'duplicate' ? undefined : { version: invoice.version, ...input },
      }),
    // Also after a refusal, which usually means the invoice on screen is out of date.
    onSettled: refresh,
  })
}

export function useDeleteDraft(companyId: string, invoiceId: string) {
  const refresh = useRefresh(companyId)
  return useMutation({
    mutationFn: () => apiVoid(`${base(companyId)}/${invoiceId}`, { method: 'DELETE' }),
    onSuccess: () => refresh(),
  })
}
