import { useEffect, useState } from 'react'
import { useWatch } from 'react-hook-form'
import { Notice } from '@/components/notice'
import { errorMessage } from '@/lib/api'
import { amountsSchema, type AmountsValues } from './document-schema'
import { TotalsList } from './totals-list'
import { useCalculation, type Resource } from './use-documents'

const TYPING_PAUSE_MS = 350

/** Totals from the server, refreshed after a pause in typing. */
export function LiveTotals({ companyId, resource }: { companyId: string; resource: Resource }) {
  const [kind, issue_date, prices_include_tax, items] = useWatch<
    AmountsValues,
    ['kind', 'issue_date', 'prices_include_tax', 'items']
  >({ name: ['kind', 'issue_date', 'prices_include_tax', 'items'] })
  // Compared as text, so typing in an unrelated field does not start another request.
  const current = JSON.stringify({ kind, issue_date, prices_include_tax, items })
  const [settled, setSettled] = useState(current)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(current), TYPING_PAUSE_MS)
    return () => clearTimeout(timer)
  }, [current])

  const parsed = amountsSchema.safeParse(JSON.parse(settled))
  const { data, error, isPlaceholderData } = useCalculation(
    companyId,
    resource,
    parsed.success ? parsed.data : null,
  )
  const isCurrent = parsed.success && settled === current && !isPlaceholderData

  return (
    <div aria-live="polite">
      {error && parsed.success && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && parsed.success && !error ? (
        <div className={isCurrent ? undefined : 'opacity-50'}>
          <TotalsList totals={data} isTaxed={kind === 'sales_tax'} />
        </div>
      ) : (
        !error && (
          <p className="text-sm text-muted-foreground lg:text-right">
            Totals appear once each item has a description, quantity and price.
          </p>
        )
      )}
    </div>
  )
}
