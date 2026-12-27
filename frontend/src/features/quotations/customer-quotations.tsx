import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Skeleton } from '@/components/ui/skeleton'
import { PageSection } from '@/features/documents/document-history'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'
import { QuotationTable } from './quotation-table'
import { useQuotations } from './use-quotations'

export function CustomerQuotations({
  companyId,
  customerId,
}: {
  companyId: string
  customerId: string
}) {
  const [page, setPage] = useState(1)
  const { data, error, isPending } = useQuotations(companyId, { customer_id: customerId, page })
  return (
    <PageSection title="Quotations">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading quotations" />}
      {data && (
        <>
          <QuotationTable quotations={data.items} empty="No quotations yet" showCustomer={false} />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </PageSection>
  )
}
