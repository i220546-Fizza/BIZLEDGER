import { useState } from 'react'
import { Notice } from '@/components/notice'
import { PageSection } from '@/features/documents/document-history'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'
import { PaymentTable } from './payment-table'
import { usePayments } from './use-payments'

export function InvoicePayments(props: { companyId: string; invoiceId: string }) {
  return (
    <List
      companyId={props.companyId}
      filter={{ invoice_id: props.invoiceId }}
      invoiceId={props.invoiceId}
    />
  )
}

export function CustomerPayments(props: { companyId: string; customerId: string }) {
  return <List companyId={props.companyId} filter={{ customer_id: props.customerId }} />
}

function List({
  companyId,
  filter,
  invoiceId,
}: {
  companyId: string
  filter: Record<string, string>
  invoiceId?: string
}) {
  const [page, setPage] = useState(1)
  const { data, error } = usePayments(companyId, { ...filter, page })
  return (
    <PageSection title="Payments">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && (
        <>
          <PaymentTable
            payments={data.items}
            empty="No payments yet"
            showCustomer={false}
            invoiceId={invoiceId}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </PageSection>
  )
}
