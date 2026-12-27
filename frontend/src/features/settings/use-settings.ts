import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { api, apiVoid } from '@/lib/api'

const documentSettingsSchema = z.object({
  accent_color: z.string(),
  show_side_strip: z.boolean(),
  show_amount_in_words: z.boolean(),
  invoice_note: z.string().nullable(),
  prices_include_tax: z.boolean(),
  payment_terms: z.string().nullable(),
  due_days: z.number().nullable(),
  quotation_terms: z.string().nullable(),
  quotation_valid_days: z.number().nullable(),
})
const taxRateSchema = z.object({
  id: z.uuid(),
  tax_category: z.enum(['standard', 'reduced']),
  rate: z.string(),
  effective_from: z.string(),
})
const sequenceSchema = z.object({
  kind: z.enum(['sales_tax', 'non_tax', 'credit_note', 'quotation', 'receipt']),
  prefix: z.string(),
  next_number: z.number(),
})

export type DocumentSettings = z.infer<typeof documentSettingsSchema>
export type TaxRate = z.infer<typeof taxRateSchema>
export type Sequence = z.infer<typeof sequenceSchema>

const base = (companyId: string) => `/companies/${companyId}/settings`

export function useDocumentSettings(companyId: string) {
  return useQuery({
    queryKey: ['document-settings', companyId],
    queryFn: ({ signal }) =>
      api(`${base(companyId)}/documents`, documentSettingsSchema, { signal }),
  })
}

export function useTaxRates(companyId: string) {
  return useQuery({
    queryKey: ['tax-rates', companyId],
    queryFn: ({ signal }) =>
      api(`${base(companyId)}/tax-rates`, z.array(taxRateSchema), { signal }),
  })
}

export function useSequences(companyId: string) {
  return useQuery({
    queryKey: ['numbering', companyId],
    queryFn: ({ signal }) =>
      api(`${base(companyId)}/numbering`, z.array(sequenceSchema), { signal }),
  })
}

function useRefresh(...keys: string[]) {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(
      [...keys, 'activity'].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
    )
}

export function useSaveDocumentSettings(companyId: string) {
  return useMutation({
    mutationFn: (body: object) =>
      api(`${base(companyId)}/documents`, documentSettingsSchema, { method: 'PUT', body }),
    onSuccess: useRefresh('document-settings'),
  })
}

export function useAddTaxRate(companyId: string) {
  return useMutation({
    mutationFn: (body: object) =>
      api(`${base(companyId)}/tax-rates`, taxRateSchema, { method: 'POST', body }),
    onSuccess: useRefresh('tax-rates', 'calculation'),
  })
}

export function useDeleteTaxRate(companyId: string) {
  return useMutation({
    mutationFn: (id: string) =>
      apiVoid(`${base(companyId)}/tax-rates/${id}`, { method: 'DELETE' }),
    onSuccess: useRefresh('tax-rates', 'calculation'),
  })
}

export function useSaveSequence(companyId: string, kind: Sequence['kind']) {
  return useMutation({
    mutationFn: (body: object) =>
      api(`${base(companyId)}/numbering/${kind}`, sequenceSchema, { method: 'PUT', body }),
    onSuccess: useRefresh('numbering'),
  })
}
