import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import {
  documentFields,
  kindSchema,
  type DocumentKind,
  linkSchema,
  lineSchema,
  useRefreshDocuments,
} from '@/features/documents/use-documents'
import { listQuery } from '@/features/records/use-list-params'
import { api, apiVoid } from '@/lib/api'

/**
 * The two documents a sale can have. Both are invoices to the API, which tells them
 * apart by kind, but people write, list and number them separately.
 */
export const DOCUMENTS = {
  sales_tax: {
    path: '/invoices',
    name: 'Sales tax invoice',
    plural: 'Sales tax invoices',
    about: 'For sales with sales tax. Shows the tax and both tax registrations.',
  },
  non_tax: {
    path: '/cash-memos',
    name: 'Cash memo',
    plural: 'Cash memos',
    about: 'For simple sales without sales tax, usually paid on the spot.',
  },
} as const
/** The name inside a sentence. */
export const nameOf = (kind: DocumentKind) => DOCUMENTS[kind].name.toLowerCase()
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

export const invoiceSummarySchema = z.object({
  id: z.uuid(),
  kind: kindSchema,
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
const itemSchema = lineSchema.extend({ quantity_credited: z.string() })
const invoiceSchema = invoiceSummarySchema.extend({
  ...documentFields,
  was_sent: z.boolean(),
  payment_terms: z.string().nullable(),
  amount_credited: z.string(),
  amount_paid: z.string(),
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
  quotation: z.object({ id: z.uuid(), number: z.string(), total: z.string() }).nullable(),
  corrects: linkSchema.nullable(),
  corrected_by: z.array(linkSchema),
  cancel_reason: z.string().nullable(),
  blockers: z.array(z.string()),
  reminders: z.array(z.string()),
})
const pageSchema = z.object({ items: z.array(invoiceSummarySchema), total: z.number() })

export type InvoiceSummary = z.infer<typeof invoiceSummarySchema>
export type Invoice = z.infer<typeof invoiceSchema>
export type InvoiceItem = z.infer<typeof itemSchema>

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

/** Create a draft, or replace the content of one when invoiceId is given. */
export function useSaveInvoice(companyId: string, invoiceId?: string) {
  const refresh = useRefreshDocuments(companyId, 'invoices')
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
  const refresh = useRefreshDocuments(companyId, 'invoices')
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
  const refresh = useRefreshDocuments(companyId, 'invoices')
  return useMutation({
    mutationFn: () => apiVoid(`${base(companyId)}/${invoiceId}`, { method: 'DELETE' }),
    onSuccess: () => refresh(),
  })
}
