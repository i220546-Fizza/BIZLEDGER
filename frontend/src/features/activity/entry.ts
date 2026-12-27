import { z } from 'zod'

export const entrySchema = z.object({
  id: z.uuid(),
  created_at: z.string(),
  action: z.string(),
  subject: z.string(),
  actor_name: z.string().nullable(),
  company_name: z.string().nullable(),
  details: z.record(z.string(), z.unknown()),
})
