import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { entrySchema } from '@/features/activity/entry'
import { api } from '@/lib/api'

/** Records with a number, a PDF and a history. The name is also the path in the API. */
export type Resource = 'invoices' | 'quotations' | 'payments'

export const kindSchema = z.enum(['sales_tax', 'non_tax'])
const taxCategory = z.enum(['standard', 'reduced', 'zero_rated', 'exempt'])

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
export const lineSchema = z.object({
  ...lineAmounts,
  id: z.uuid(),
  product_id: z.uuid().nullable(),
  description: z.string(),
  quantity: z.string(),
  unit: z.string().nullable(),
  unit_price: z.string(),
  discount: z.string(),
  tax_category: taxCategory.nullable(),
})
export const linkSchema = z.object({ id: z.uuid(), number: z.string().nullable() })
export const documentFields = {
  ...totals,
  version: z.number(),
  is_final: z.boolean(),
  notes: z.string().nullable(),
  prices_include_tax: z.boolean(),
  buyer: z.object({
    name: z.string(),
    address: z.string().nullable(),
    ntn: z.string().nullable(),
    strn: z.string().nullable(),
  }),
}
const contentSchema = z.object({
  ...documentFields,
  kind: kindSchema,
  items: z.array(lineSchema),
})
const calculationSchema = z.object({ ...totals, items: z.array(z.object(lineAmounts)) })
const historySchema = z.object({ entries: z.array(entrySchema) })

export type DocumentKind = z.infer<typeof kindSchema>
export type DocumentContent = z.infer<typeof contentSchema>
export type Line = z.infer<typeof lineSchema>
export type Totals = Pick<DocumentContent, keyof typeof totals>

/** Totals worked out by the server, which does all the arithmetic. */
export function useCalculation(companyId: string, resource: Resource, body: object | null) {
  return useQuery({
    queryKey: ['calculation', companyId, resource, body],
    enabled: body !== null,
    placeholderData: keepPreviousData,
    retry: false,
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/${resource}/calculate`, calculationSchema, {
        method: 'POST',
        body,
        signal,
      }),
  })
}

export function useDocumentHistory(companyId: string, resource: Resource, id: string) {
  return useQuery({
    queryKey: [resource, companyId, id, 'history'],
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/${resource}/${id}/history`, historySchema, { signal }),
  })
}

const AFFECTED = [
  'invoices',
  'quotations',
  'payments',
  'balance',
  'report',
  'dashboard',
  'activity',
  'numbering',
]

/** Call after a change. These records can change each other's status and balance. */
export function useRefreshDocuments(companyId: string, resource: Resource) {
  const queryClient = useQueryClient()
  return (saved?: { id: string }) => {
    // Straight into the cache, so that a form opened next starts from this version.
    if (saved) queryClient.setQueryData([resource, companyId, saved.id], saved)
    for (const key of AFFECTED) void queryClient.invalidateQueries({ queryKey: [key] })
  }
}
