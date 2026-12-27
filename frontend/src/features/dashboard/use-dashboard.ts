import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { invoiceSummarySchema } from '@/features/invoices/use-invoices'
import { paymentSummarySchema } from '@/features/payments/use-payments'
import { api } from '@/lib/api'

const dashboardSchema = z.object({
  total_sales: z.string(),
  outstanding: z.string(),
  invoices: z.number(),
  paid: z.number(),
  partially_paid: z.number(),
  unpaid: z.number(),
  credited: z.number(),
  overdue: z.number(),
  quotations: z.object({
    issued: z.number(),
    open: z.number(),
    accepted: z.number(),
    rejected: z.number(),
    expired: z.number(),
  }),
  months: z.array(z.object({ month: z.string(), amount: z.string() })),
  top_customers: z.array(
    z.object({
      company_id: z.uuid(),
      customer_id: z.uuid(),
      name: z.string(),
      amount: z.string(),
    }),
  ),
  recent_invoices: z.array(
    invoiceSummarySchema.extend({ company_id: z.uuid(), company_name: z.string() }),
  ),
  recent_payments: z.array(
    paymentSummarySchema.extend({ company_id: z.uuid(), company_name: z.string() }),
  ),
})

export type Dashboard = z.infer<typeof dashboardSchema>

/** Figures for one company, or for all the user's companies when companyId is null. */
export function useDashboard(companyId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['dashboard', companyId],
    enabled,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      api(companyId ? `/dashboard?company_id=${companyId}` : '/dashboard', dashboardSchema, {
        signal,
      }),
  })
}
