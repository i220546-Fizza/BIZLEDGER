import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { listQuery } from '@/features/records/use-list-params'
import { api } from '@/lib/api'

const customerSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  business_name: z.string().nullable(),
  contact_person: z.string().nullable(),
  email: z.string().nullable(),
  phone: z.string().nullable(),
  billing_address: z.string().nullable(),
  shipping_address: z.string().nullable(),
  ntn: z.string().nullable(),
  strn: z.string().nullable(),
  notes: z.string().nullable(),
  is_active: z.boolean(),
})
const pageSchema = z.object({ items: z.array(customerSchema), total: z.number() })

export type Customer = z.infer<typeof customerSchema>

export function useCustomers(
  companyId: string,
  filters: { search: string; status: string; page: number },
) {
  return useQuery({
    queryKey: ['customers', companyId, 'list', filters],
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/customers?${listQuery(filters)}`, pageSchema, { signal }),
  })
}

export function useCustomer(companyId: string, customerId: string) {
  return useQuery({
    queryKey: ['customers', companyId, customerId],
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/customers/${customerId}`, customerSchema, { signal }),
  })
}

/** Add a customer, or change one when customerId is given. */
export function useSaveCustomer(companyId: string, customerId?: string) {
  const queryClient = useQueryClient()
  const base = `/companies/${companyId}/customers`
  return useMutation({
    mutationFn: (body: Record<string, string | boolean>) =>
      customerId
        ? api(`${base}/${customerId}`, customerSchema, { method: 'PATCH', body })
        : api(base, customerSchema, { method: 'POST', body }),
    onSuccess: (customer) => {
      queryClient.setQueryData(['customers', companyId, customer.id], customer)
      void queryClient.invalidateQueries({ queryKey: ['customers', companyId, 'list'] })
      void queryClient.invalidateQueries({ queryKey: ['activity'] })
    },
  })
}
