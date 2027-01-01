import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { api } from '@/lib/api'

const accountStatus = z.enum(['active', 'invited', 'deactivated'])

const roleSchema = z.object({ code: z.string(), name: z.string(), description: z.string() })

const employeeSchema = z.object({
  id: z.uuid(),
  user_id: z.uuid(),
  full_name: z.string(),
  email: z.string(),
  role_code: z.string(),
  role_name: z.string(),
  is_active: z.boolean(),
  account_status: accountStatus,
})

const linkSchema = z.object({ emailed: z.boolean(), link: z.string().nullable() })
const createdSchema = z.object({ employee: employeeSchema, password_link: linkSchema.nullable() })

const accountSchema = z.object({
  id: z.uuid(),
  full_name: z.string(),
  email: z.string(),
  is_super_admin: z.boolean(),
  status: accountStatus,
  has_company: z.boolean(),
})

export type NewEmployee = {
  full_name: string
  email: string
  role_code: string
  /** The answer when someone had already registered this email themselves. */
  registered_account?: 'keep' | 'replace'
}
export type Employee = z.infer<typeof employeeSchema>
export type PasswordLink = z.infer<typeof linkSchema>
export type Account = z.infer<typeof accountSchema>

export function useRoles() {
  return useQuery({
    queryKey: ['roles'],
    staleTime: Infinity,
    queryFn: ({ signal }) => api('/roles', z.array(roleSchema), { signal }),
  })
}

export function useEmployees(companyId: string) {
  return useQuery({
    queryKey: ['employees', companyId],
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/employees`, z.array(employeeSchema), { signal }),
  })
}

export function useAccounts() {
  return useQuery({
    queryKey: ['accounts'],
    queryFn: ({ signal }) => api('/users', z.array(accountSchema), { signal }),
  })
}

function useRefreshPeople() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(
      ['employees', 'accounts', 'activity'].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      ),
    )
}

export function useAddEmployee(companyId: string) {
  const onSuccess = useRefreshPeople()
  return useMutation({
    mutationFn: (body: NewEmployee) =>
      api(`/companies/${companyId}/employees`, createdSchema, { method: 'POST', body }),
    onSuccess,
  })
}

export function useUpdateEmployee(companyId: string, employeeId: string) {
  const onSuccess = useRefreshPeople()
  return useMutation({
    mutationFn: (body: { role_code?: string; is_active?: boolean }) =>
      api(`/companies/${companyId}/employees/${employeeId}`, employeeSchema, {
        method: 'PATCH',
        body,
      }),
    onSuccess,
  })
}

export function useCreatePasswordLink(companyId: string, employeeId: string) {
  return useMutation({
    mutationFn: () =>
      api(`/companies/${companyId}/employees/${employeeId}/password-link`, linkSchema, {
        method: 'POST',
      }),
  })
}

export function useSetAccountActive() {
  const onSuccess = useRefreshPeople()
  return useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api(`/users/${id}`, accountSchema, { method: 'PATCH', body: { is_active } }),
    onSuccess,
  })
}
