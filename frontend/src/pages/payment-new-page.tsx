import { useSearchParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { useCustomer } from '@/features/customers/use-customers'
import { useInvoice } from '@/features/invoices/use-invoices'
import { PaymentForm } from '@/features/payments/payment-form'
import { errorMessage } from '@/lib/api'

/** Opened empty, or for an invoice or a customer named in the address. */
export function PaymentNewPage() {
  const [params] = useSearchParams()
  const invoiceId = params.get('invoice')
  const customerId = params.get('customer')
  return (
    <CompanyRequired title="Record payment" permission="payments.manage">
      {(company) => (
        <div key={company.id}>
          <BackLink to="/payments">Payments</BackLink>
          <PageHeader title="Record payment" description={company.name} />
          {invoiceId ? (
            <ForInvoice companyId={company.id} invoiceId={invoiceId} />
          ) : customerId ? (
            <ForCustomer companyId={company.id} customerId={customerId} />
          ) : (
            <PaymentForm companyId={company.id} start={{}} />
          )}
        </div>
      )}
    </CompanyRequired>
  )
}

function ForInvoice({ companyId, invoiceId }: { companyId: string; invoiceId: string }) {
  const { data: invoice, error } = useInvoice(companyId, invoiceId)
  if (error) return <Notice tone="problem">{errorMessage(error)}</Notice>
  if (!invoice) return <Loading />
  return (
    <PaymentForm
      companyId={companyId}
      start={{ customer: { id: invoice.customer_id, name: invoice.customer_name }, invoice }}
    />
  )
}

function ForCustomer({ companyId, customerId }: { companyId: string; customerId: string }) {
  const { data: customer, error } = useCustomer(companyId, customerId)
  if (error) return <Notice tone="problem">{errorMessage(error)}</Notice>
  if (!customer) return <Loading />
  const name = customer.business_name ?? customer.name
  return <PaymentForm companyId={companyId} start={{ customer: { id: customer.id, name } }} />
}

const Loading = () => <Skeleton className="h-96" role="status" aria-label="Loading" />
