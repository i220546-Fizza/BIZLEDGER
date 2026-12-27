import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { listQuery } from '@/features/records/use-list-params'
import { api, apiVoid } from '@/lib/api'

export const STATUSES = {
  queued: 'Waiting',
  sending: 'Sending',
  sent: 'Sent',
  failed: 'Not sent',
} as const
export type EmailStatus = keyof typeof STATUSES

const typeSchema = z.enum(['invoice', 'quotation', 'receipt'])
const emailSchema = z.object({
  id: z.uuid(),
  document_type: typeSchema,
  document_id: z.uuid(),
  document_number: z.string(),
  to: z.array(z.string()),
  subject: z.string(),
  message: z.string(),
  status: z.enum(Object.keys(STATUSES) as [EmailStatus, ...EmailStatus[]]),
  attempts: z.number(),
  last_error: z.string().nullable(),
  sender_name: z.string(),
  created_at: z.string(),
  next_attempt_at: z.string().nullable(),
  sent_at: z.string().nullable(),
})
const pageSchema = z.object({ items: z.array(emailSchema), total: z.number() })
const draftSchema = z.object({
  is_set_up: z.boolean(),
  to: z.string(),
  subject: z.string(),
  message: z.string(),
})
const setupSchema = z.object({
  can_save_password: z.boolean(),
  settings: z
    .object({
      host: z.string(),
      port: z.number(),
      security: z.enum(['starttls', 'ssl', 'none']),
      username: z.string().nullable(),
      has_password: z.boolean(),
      from_name: z.string(),
      from_address: z.string(),
    })
    .nullable(),
})
const testSchema = z.object({
  ok: z.boolean(),
  sent_to: z.string(),
  error: z.string().nullable(),
})

export type Email = z.infer<typeof emailSchema>
export type EmailDraft = z.infer<typeof draftSchema>
export type EmailSettings = NonNullable<z.infer<typeof setupSchema>['settings']>
/** What an email is about. A receipt is the PDF of a payment. */
export type DocumentRef = { type: z.infer<typeof typeSchema>; id: string }

const SOON_MS = 3_000
const LATER_MS = 30_000

export const isUnderway = (email: Email) =>
  email.status === 'sending' || (email.status === 'queued' && !email.next_attempt_at)

export function useEmails(companyId: string, filters: Record<string, string | number>) {
  return useQuery({
    queryKey: ['emails', companyId, 'list', filters],
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/emails?${listQuery(filters)}`, pageSchema, { signal }),
    placeholderData: keepPreviousData,
    // Emails are sent in the background, so ask again until each one is done.
    refetchInterval: ({ state }) => {
      const emails = state.data?.items ?? []
      if (emails.some(isUnderway)) return SOON_MS
      return emails.some(({ status }) => status === 'queued') && LATER_MS
    },
  })
}

export function useEmailDraft(companyId: string, { type, id }: DocumentRef) {
  return useQuery({
    queryKey: ['emails', companyId, 'draft', type, id],
    // The customer's address may have changed since.
    gcTime: 0,
    queryFn: ({ signal }) =>
      api(
        `/companies/${companyId}/emails/draft?document_type=${type}&document_id=${id}`,
        draftSchema,
        { signal },
      ),
  })
}

function useRefresh(...keys: string[]) {
  const queryClient = useQueryClient()
  return () => {
    for (const key of keys) void queryClient.invalidateQueries({ queryKey: [key] })
  }
}

/** A sent invoice changes its status, so documents are read again too. */
export const useRefreshAfterSending = () =>
  useRefresh('invoices', 'quotations', 'payments', 'dashboard', 'activity')

export function useSendEmail(companyId: string) {
  return useMutation({
    mutationFn: (body: object) =>
      api(`/companies/${companyId}/emails`, emailSchema, { method: 'POST', body }),
    onSuccess: useRefresh('emails'),
  })
}

export function useRetryEmail(companyId: string) {
  return useMutation({
    mutationFn: (id: string) =>
      api(`/companies/${companyId}/emails/${id}/retry`, emailSchema, { method: 'POST' }),
    onSettled: useRefresh('emails'),
  })
}

const settingsPath = (companyId: string) => `/companies/${companyId}/settings/email`

export function useEmailSettings(companyId: string) {
  return useQuery({
    queryKey: ['email-settings', companyId],
    queryFn: ({ signal }) => api(settingsPath(companyId), setupSchema, { signal }),
  })
}

export function useSaveEmailSettings(companyId: string) {
  return useMutation({
    mutationFn: (body: object) =>
      api(settingsPath(companyId), setupSchema, { method: 'PUT', body }),
    onSuccess: useRefresh('email-settings', 'activity'),
  })
}

export function useRemoveEmailSettings(companyId: string) {
  return useMutation({
    mutationFn: () => apiVoid(settingsPath(companyId), { method: 'DELETE' }),
    onSuccess: useRefresh('email-settings', 'activity'),
  })
}

export function useTestEmail(companyId: string) {
  return useMutation({
    mutationFn: () => api(`${settingsPath(companyId)}/test`, testSchema, { method: 'POST' }),
  })
}
