import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { api } from '@/lib/api'

const optionsSchema = z.object({
  registration_open: z.boolean(),
  /** The next account to register becomes the owner. */
  first_account: z.boolean(),
  /** Whether the server can email a reset link. */
  email_reset: z.boolean(),
})

export function useSignInOptions() {
  return useQuery({
    queryKey: ['sign-in-options'],
    queryFn: ({ signal }) => api('/auth/options', optionsSchema, { signal, anonymous: true }),
  })
}
