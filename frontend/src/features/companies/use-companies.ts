import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { apiGet } from '@/lib/api'

const companySchema = z.object({
  id: z.uuid(),
  name: z.string(),
  slug: z.string(),
  missing_details: z.array(z.string()),
})

export type Company = z.infer<typeof companySchema>

export function useCompanies() {
  return useQuery({
    queryKey: ['companies'],
    queryFn: ({ signal }) => apiGet('/companies', z.array(companySchema), { signal }),
  })
}
