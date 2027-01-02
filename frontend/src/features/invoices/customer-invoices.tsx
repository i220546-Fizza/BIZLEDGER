import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Skeleton } from '@/components/ui/skeleton'
import { PageSection } from '@/features/documents/document-history'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'
import { InvoiceTable } from './invoice-table'
import { useInvoices } from './use-invoices'

export function CustomerInvoices({
  companyId,
  customerId,
}: {
  companyId: string
  customerId: string
}) {
  const [page, setPage] = useState(1)
  const { data, error, isPending } = useInvoices(companyId, { customer_id: customerId, page })
  return (
    <PageSection title="Invoices and cash memos">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading invoices and cash memos" />}
      {data && (
        <>
          <InvoiceTable invoices={data.items} empty="No invoices or cash memos yet" ofCustomer />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </PageSection>
  )
}
