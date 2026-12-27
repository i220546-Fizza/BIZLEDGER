import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { listQuery } from '@/features/records/use-list-params'
import { api, apiVoid } from '@/lib/api'

export const KINDS = { product: 'Product', service: 'Service' } as const
export const TAX_CATEGORIES = {
  standard: 'Standard rate',
  reduced: 'Reduced rate',
  zero_rated: 'Zero-rated',
  exempt: 'Exempt',
} as const

const categorySchema = z.object({ id: z.uuid(), name: z.string() })
const productSchema = z.object({
  id: z.uuid(),
  kind: z.enum(['product', 'service']),
  name: z.string(),
  sku: z.string().nullable(),
  description: z.string().nullable(),
  category: categorySchema.nullable(),
  unit: z.string().nullable(),
  default_price: z.string().nullable(),
  tax_category: z.enum(['standard', 'reduced', 'zero_rated', 'exempt']),
  is_active: z.boolean(),
})
const pageSchema = z.object({ items: z.array(productSchema), total: z.number() })

export type Category = z.infer<typeof categorySchema>
export type Product = z.infer<typeof productSchema>

export function useProducts(
  companyId: string,
  filters: { search: string; status: string; category_id: string; page: number },
) {
  return useQuery({
    queryKey: ['products', companyId, filters],
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/products?${listQuery(filters)}`, pageSchema, { signal }),
  })
}

export function useCategories(companyId: string) {
  return useQuery({
    queryKey: ['categories', companyId],
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/categories`, z.array(categorySchema), { signal }),
  })
}

function useRefreshCatalogue(companyId: string) {
  const queryClient = useQueryClient()
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ['products', companyId] }),
      queryClient.invalidateQueries({ queryKey: ['categories', companyId] }),
      queryClient.invalidateQueries({ queryKey: ['activity'] }),
    ])
}

/** Add a product, or change one when productId is given. */
export function useSaveProduct(companyId: string, productId?: string) {
  const onSuccess = useRefreshCatalogue(companyId)
  const base = `/companies/${companyId}/products`
  return useMutation({
    mutationFn: (body: Record<string, string | boolean>) =>
      productId
        ? api(`${base}/${productId}`, productSchema, { method: 'PATCH', body })
        : api(base, productSchema, { method: 'POST', body }),
    onSuccess,
  })
}

/** Add a category, or rename one when id is given. */
export function useSaveCategory(companyId: string) {
  const onSuccess = useRefreshCatalogue(companyId)
  const base = `/companies/${companyId}/categories`
  return useMutation({
    mutationFn: ({ id, name }: { id?: string; name: string }) =>
      id
        ? api(`${base}/${id}`, categorySchema, { method: 'PATCH', body: { name } })
        : api(base, categorySchema, { method: 'POST', body: { name } }),
    onSuccess,
  })
}

export function useDeleteCategory(companyId: string) {
  const onSuccess = useRefreshCatalogue(companyId)
  return useMutation({
    mutationFn: (id: string) =>
      apiVoid(`/companies/${companyId}/categories/${id}`, { method: 'DELETE' }),
    onSuccess,
  })
}
