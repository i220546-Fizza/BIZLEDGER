import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/api'
import { formatDay } from '@/lib/dates'
import { fromCents, toCents } from '@/lib/money'
import { check, type Shares, type Target } from './allocate'
import { AllocationTable } from './allocation-table'
import { useChangePayment, useOpenInvoices, type Payment } from './use-payments'

/** Edit which invoices a recorded payment settles. */
export function ChangeAllocations({
  companyId,
  payment,
  onClose,
}: {
  companyId: string
  payment: Payment
  onClose: () => void
}) {
  const change = useChangePayment(companyId, payment)
  const open = useOpenInvoices(companyId, payment.customer_id)
  const [shares, setShares] = useState<Shares>(() =>
    Object.fromEntries(payment.allocations.map((row) => [row.invoice_id, row.amount])),
  )
  if (open.error) return <Notice tone="problem">{errorMessage(open.error)}</Notice>
  if (!open.data) return null

  // What this payment already settles can be used again, also on invoices it paid in full.
  const settled = new Map(payment.allocations.map((row) => [row.invoice_id, row]))
  const targets: Target[] = payment.allocations
    .filter((row) => !open.data.some(({ id }) => id === row.invoice_id))
    .map((row) => ({
      id: row.invoice_id,
      number: row.invoice_number,
      detail: 'Paid in full',
      available: row.amount,
    }))
  for (const invoice of open.data) {
    const mine = toCents(settled.get(invoice.id)?.amount ?? '0')
    targets.push({
      id: invoice.id,
      number: invoice.number ?? '',
      detail: `Dated ${formatDay(invoice.issue_date)}`,
      available: fromCents(toCents(invoice.balance) + mine),
    })
  }
  const result = check(targets, payment.amount, shares)

  return (
    <>
      {change.error && <Notice tone="problem">{errorMessage(change.error)}</Notice>}
      <AllocationTable targets={targets} shares={shares} result={result} onChange={setShares} />
      <div className="mt-4 flex gap-2">
        <Button
          disabled={!result.isValid || change.isPending}
          onClick={() =>
            change.mutate(
              { action: 'allocations', allocations: result.allocations },
              { onSuccess: onClose },
            )
          }
        >
          Save changes
        </Button>
        <Button variant="ghost" onClick={onClose}>
          Go back
        </Button>
      </div>
    </>
  )
}
