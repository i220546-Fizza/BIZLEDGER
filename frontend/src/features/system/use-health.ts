import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { api } from '@/lib/api'

const healthSchema = z.object({
  status: z.enum(['ok', 'unavailable']),
  version: z.string(),
  environment: z.string(),
  database: z.enum(['connected', 'disconnected']),
  migrations: z.enum(['current', 'pending', 'unknown']),
})

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    // A 503 from this endpoint still carries a full report.
    queryFn: ({ signal }) => api('/health', healthSchema, { signal, alsoAccept: [503], anonymous: true }),
    refetchInterval: 30_000,
    retry: false,
  })
}
