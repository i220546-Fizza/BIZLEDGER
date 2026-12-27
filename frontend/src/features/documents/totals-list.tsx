import { formatMoney, isZero } from '@/lib/money'
import type { Totals } from './use-documents'

export function TotalsList({ totals, isTaxed }: { totals: Totals; isTaxed: boolean }) {
  return (
    <dl className="ml-auto w-full max-w-xs space-y-1.5 text-sm tabular-nums">
      <Row label={isTaxed ? 'Subtotal (excluding tax)' : 'Subtotal'} amount={totals.subtotal} />
      {!isZero(totals.discount_total) && (
        <Row label="Discount" amount={totals.discount_total} minus />
      )}
      {isTaxed && <Row label="Sales tax" amount={totals.tax_total} />}
      <div className="flex justify-between gap-6 border-t pt-2 text-base font-semibold">
        <dt>Grand total</dt>
        <dd>{formatMoney(totals.total)}</dd>
      </div>
    </dl>
  )
}

function Row({ label, amount, minus }: { label: string; amount: string; minus?: boolean }) {
  return (
    <div className="flex justify-between gap-6">
      <dt className="text-muted-foreground">{label}</dt>
      <dd>
        {minus && '−'}
        {formatMoney(amount)}
      </dd>
    </div>
  )
}
