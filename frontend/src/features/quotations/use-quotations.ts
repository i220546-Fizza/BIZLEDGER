import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import {
  documentFields,
  kindSchema,
  lineSchema,
  linkSchema,
  useRefreshDocuments,
} from '@/features/documents/use-documents'
import { listQuery } from '@/features/records/use-list-params'
import { api, apiVoid } from '@/lib/api'

export const KINDS = { sales_tax: 'With sales tax', non_tax: 'Without sales tax' } as const
export const STATUSES = {
  draft: 'Draft',
  sent: 'Sent',
  accepted: 'Accepted',
  rejected: 'Rejected',
  expired: 'Expired',
  converted: 'Converted to cash memo',
} as const
export type QuotationStatus = keyof typeof STATUSES

const summarySchema = z.object({
  id: z.uuid(),
  kind: kindSchema,
  status: z.enum(Object.keys(STATUSES) as [QuotationStatus, ...QuotationStatus[]]),
  number: z.string().nullable(),
  customer_id: z.uuid(),
  customer_name: z.string(),
  issue_date: z.string(),
  valid_until: z.string(),
  total: z.string(),
})
const quotationSchema = summarySchema.extend({
  ...documentFields,
  terms: z.string().nullable(),
  accepted_on: z.string().nullable(),
  po_number: z.string().nullable(),
  reject_reason: z.string().nullable(),
  items: z.array(lineSchema),
  invoice: linkSchema.nullable(),
})
const pageSchema = z.object({ items: z.array(summarySchema), total: z.number() })

export type QuotationSummary = z.infer<typeof summarySchema>
export type Quotation = z.infer<typeof quotationSchema>

const base = (companyId: string) => `/companies/${companyId}/quotations`

export function useQuotations(companyId: string, filters: Record<string, string | number>) {
  return useQuery({
    queryKey: ['quotations', companyId, 'list', filters],
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      api(`${base(companyId)}?${listQuery(filters)}`, pageSchema, { signal }),
  })
}

export function useQuotation(companyId: string, quotationId: string) {
  return useQuery({
    queryKey: ['quotations', companyId, quotationId],
    queryFn: ({ signal }) =>
      api(`${base(companyId)}/${quotationId}`, quotationSchema, { signal }),
  })
}

/** Create a draft, or replace the content of one when quotationId is given. */
export function useSaveQuotation(companyId: string, quotationId?: string) {
  const refresh = useRefreshDocuments(companyId, 'quotations')
  return useMutation({
    mutationFn: (body: object) =>
      quotationId
        ? api(`${base(companyId)}/${quotationId}`, quotationSchema, { method: 'PUT', body })
        : api(base(companyId), quotationSchema, { method: 'POST', body }),
    onSuccess: refresh,
  })
}

export type QuotationAction = 'issue' | 'accept' | 'reject' | 'reopen' | 'duplicate'
type ActionInput = {
  action: QuotationAction
  reason?: string
  accepted_on?: string
  po_number?: string
}

/** Move a quotation along. The server refuses when someone has changed it since. */
export function useQuotationAction(companyId: string, quotation: Quotation) {
  const refresh = useRefreshDocuments(companyId, 'quotations')
  return useMutation({
    mutationFn: ({ action, ...input }: ActionInput) =>
      api(`${base(companyId)}/${quotation.id}/${action}`, quotationSchema, {
        method: 'POST',
        body: action === 'duplicate' ? undefined : { version: quotation.version, ...input },
      }),
    // Also after a refusal, which usually means the quotation on screen is out of date.
    onSettled: refresh,
  })
}

/** Returns the id of the new invoice draft. */
export function useConvertQuotation(companyId: string, quotation: Quotation) {
  const refresh = useRefreshDocuments(companyId, 'quotations')
  return useMutation({
    mutationFn: () =>
      api(`${base(companyId)}/${quotation.id}/convert`, z.object({ id: z.uuid() }), {
        method: 'POST',
        body: { version: quotation.version },
      }),
    onSettled: () => refresh(),
  })
}

export function useDeleteQuotation(companyId: string, quotationId: string) {
  const refresh = useRefreshDocuments(companyId, 'quotations')
  return useMutation({
    mutationFn: () => apiVoid(`${base(companyId)}/${quotationId}`, { method: 'DELETE' }),
    onSuccess: () => refresh(),
  })
}
