import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { api } from '@/lib/api'

const registrationSchema = z.object({ open: z.boolean() })

/** Whether the first account can still be registered. */
export function useRegistration() {
  return useQuery({
    queryKey: ['registration'],
    queryFn: ({ signal }) =>
      api('/auth/registration', registrationSchema, { signal, anonymous: true }),
  })
}
