import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { api, apiBlob } from '@/lib/api'

export type Permission =
  | 'company.view'
  | 'company.edit'
  | 'employees.view'
  | 'employees.manage'
  | 'audit.view'
  | 'customers.view'
  | 'customers.manage'
  | 'products.view'
  | 'products.manage'
  | 'invoices.view'
  | 'invoices.create'
  | 'invoices.approve'
  | 'quotations.view'
  | 'quotations.manage'
  | 'payments.view'
  | 'payments.manage'
  | 'emails.send'
  | 'reports.view'
  | 'settings.manage'

const companySummarySchema = z.object({
  id: z.uuid(),
  name: z.string(),
  slug: z.string(),
  is_active: z.boolean(),
  role: z.string(),
  permissions: z.array(z.string()),
  missing_details: z.array(z.string()),
})

const companySchema = z.object({
  id: z.uuid(),
  is_active: z.boolean(),
  name: z.string(),
  address: z.string().nullable(),
  phone: z.string().nullable(),
  email: z.string().nullable(),
  ntn: z.string().nullable(),
  strn: z.string().nullable(),
  cnic: z.string().nullable(),
  bank_details: z.string().nullable(),
  logo_version: z.string().nullable(),
  permissions: z.array(z.string()),
})

export type CompanySummary = z.infer<typeof companySummarySchema>
export type Company = z.infer<typeof companySchema>

/**
 * Whether to show a control. This only tidies the screen: the server checks the
 * permission again on every request.
 */
export function can(company: { permissions: string[] } | null, permission: Permission) {
  return company?.permissions.includes(permission) ?? false
}

export function useCompanies() {
  return useQuery({
    queryKey: ['companies'],
    queryFn: ({ signal }) => api('/companies', z.array(companySummarySchema), { signal }),
  })
}

export function useCompany(id: string) {
  return useQuery({
    queryKey: ['companies', id],
    queryFn: ({ signal }) => api(`/companies/${id}`, companySchema, { signal }),
  })
}

export function useLogo(company: Company) {
  return useQuery({
    queryKey: ['logo', company.id, company.logo_version],
    enabled: company.logo_version !== null,
    staleTime: Infinity,
    queryFn: ({ signal }) => apiBlob(`/companies/${company.id}/logo`, { signal }),
  })
}

/** A change to one company, which then refreshes the lists that show it. */
function useCompanyMutation<T>(id: string, change: (input: T) => Promise<Company>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: (company) => {
      queryClient.setQueryData(['companies', id], company)
      void queryClient.invalidateQueries({ queryKey: ['companies'], exact: true })
      void queryClient.invalidateQueries({ queryKey: ['activity'] })
    },
  })
}

export function useUpdateCompany(id: string) {
  return useCompanyMutation(id, (body: Record<string, string>) =>
    api(`/companies/${id}`, companySchema, { method: 'PATCH', body }),
  )
}

export function useSetCompanyActive(id: string) {
  return useCompanyMutation(id, (is_active: boolean) =>
    api(`/companies/${id}/status`, companySchema, { method: 'PUT', body: { is_active } }),
  )
}

export function useChangeLogo(id: string) {
  return useCompanyMutation(id, (file: File | null) => {
    if (!file) return api(`/companies/${id}/logo`, companySchema, { method: 'DELETE' })
    const body = new FormData()
    body.append('file', file)
    return api(`/companies/${id}/logo`, companySchema, { method: 'PUT', body })
  })
}

export function useCreateCompany() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (name: string) =>
      api('/companies', companySchema, { method: 'POST', body: { name } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['companies'] }),
  })
}
