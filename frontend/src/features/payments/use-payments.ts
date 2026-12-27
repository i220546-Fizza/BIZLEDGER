import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { useRefreshDocuments } from '@/features/documents/use-documents'
import { invoiceSummarySchema } from '@/features/invoices/use-invoices'
import { listQuery } from '@/features/records/use-list-params'
import { api } from '@/lib/api'

export const METHODS = {
  cash: 'Cash',
  bank_transfer: 'Bank transfer',
  cheque: 'Cheque',
  card: 'Card',
  online: 'Online payment',
  tax_withheld: 'Tax withheld by customer',
  other: 'Other',
} as const
export type PaymentMethod = keyof typeof METHODS
export const methodSchema = z.enum(Object.keys(METHODS) as [PaymentMethod, ...PaymentMethod[]])

const allocationSchema = z.object({ invoice_id: z.uuid(), amount: z.string() })
export const paymentSummarySchema = z.object({
  id: z.uuid(),
  number: z.string(),
  customer_id: z.uuid(),
  customer_name: z.string(),
  paid_on: z.string(),
  method: methodSchema,
  reference: z.string().nullable(),
  amount: z.string(),
  unapplied: z.string(),
  is_void: z.boolean(),
  allocations: z.array(allocationSchema),
})
const paymentSchema = paymentSummarySchema.extend({
  version: z.number(),
  notes: z.string().nullable(),
  void_reason: z.string().nullable(),
  allocations: z.array(
    allocationSchema.extend({ invoice_number: z.string(), invoice_total: z.string() }),
  ),
})
const pageSchema = z.object({ items: z.array(paymentSummarySchema), total: z.number() })
const balanceSchema = z.object({
  outstanding: z.string(),
  overdue: z.string(),
  unapplied: z.string(),
})

export type PaymentSummary = z.infer<typeof paymentSummarySchema>
export type Payment = z.infer<typeof paymentSchema>
export type Allocation = z.infer<typeof allocationSchema>

const base = (companyId: string) => `/companies/${companyId}/payments`

export function usePayments(companyId: string, filters: Record<string, string | number>) {
  return useQuery({
    queryKey: ['payments', companyId, 'list', filters],
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      api(`${base(companyId)}?${listQuery(filters)}`, pageSchema, { signal }),
  })
}

export function usePayment(companyId: string, paymentId: string) {
  return useQuery({
    queryKey: ['payments', companyId, paymentId],
    queryFn: ({ signal }) => api(`${base(companyId)}/${paymentId}`, paymentSchema, { signal }),
  })
}

/** The customer's invoices with something left to pay, oldest first. */
export function useOpenInvoices(companyId: string, customerId: string) {
  return useQuery({
    queryKey: ['invoices', companyId, 'open', customerId],
    enabled: customerId !== '',
    queryFn: ({ signal }) =>
      api(
        `${base(companyId)}/open-invoices?customer_id=${customerId}`,
        z.array(invoiceSummarySchema),
        { signal },
      ),
  })
}

export function useCustomerBalance(companyId: string, customerId: string) {
  return useQuery({
    queryKey: ['balance', companyId, customerId],
    queryFn: ({ signal }) =>
      api(`/companies/${companyId}/customers/${customerId}/balance`, balanceSchema, { signal }),
  })
}

export function useRecordPayment(companyId: string) {
  const refresh = useRefreshDocuments(companyId, 'payments')
  return useMutation({
    mutationFn: (body: object) => api(base(companyId), paymentSchema, { method: 'POST', body }),
    onSuccess: refresh,
  })
}

type Change =
  | { action: 'allocations'; allocations: Allocation[] }
  | { action: 'void'; reason: string }

/** Apply a payment to other invoices, or void it. The version is what the user looked at. */
export function useChangePayment(companyId: string, payment: Payment) {
  const refresh = useRefreshDocuments(companyId, 'payments')
  return useMutation({
    mutationFn: ({ action, ...input }: Change) =>
      api(`${base(companyId)}/${payment.id}/${action}`, paymentSchema, {
        method: action === 'void' ? 'POST' : 'PUT',
        body: { version: payment.version, ...input },
      }),
    onSuccess: refresh,
  })
}
