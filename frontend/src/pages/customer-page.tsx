import { useNavigate, useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { CustomerForm } from '@/features/customers/customer-form'
import { useCustomer, useSaveCustomer, type Customer } from '@/features/customers/use-customers'
import { CustomerInvoices } from '@/features/invoices/customer-invoices'
import { CustomerAccount } from '@/features/payments/customer-account'
import { CustomerPayments } from '@/features/payments/payment-lists'
import { CustomerQuotations } from '@/features/quotations/customer-quotations'
import { errorMessage } from '@/lib/api'

/** One customer, or the form for a new one when the address has no id. */
export function CustomerPage() {
  const { customerId } = useParams()
  const permission = customerId ? 'customers.view' : 'customers.manage'
  return (
    <CompanyRequired title={customerId ? 'Customer' : 'Add customer'} permission={permission}>
      {(company) => (
        <>
          <BackLink to="/customers">Customers</BackLink>
          {customerId ? (
            <ExistingCustomer key={customerId} company={company} customerId={customerId} />
          ) : (
            <NewCustomer key={company.id} company={company} />
          )}
        </>
      )}
    </CompanyRequired>
  )
}

function NewCustomer({ company }: { company: CompanySummary }) {
  const navigate = useNavigate()
  return (
    <>
      <PageHeader title="Add customer" description={`For ${company.name}`} />
      <CustomerForm
        companyId={company.id}
        editable
        onCreated={(customer) => navigate(`/customers/${customer.id}`, { replace: true })}
      />
    </>
  )
}

function ExistingCustomer({
  company,
  customerId,
}: {
  company: CompanySummary
  customerId: string
}) {
  const { data: customer, error, isPending } = useCustomer(company.id, customerId)
  const editable = can(company, 'customers.manage')

  if (isPending) return <Skeleton className="h-96" role="status" aria-label="Loading customer" />
  if (error) {
    return (
      <>
        <PageHeader title="Customer" description={company.name} />
        <Notice tone="problem">{errorMessage(error)}</Notice>
      </>
    )
  }
  return (
    <>
      <PageHeader
        title={customer.name}
        description={company.name}
        action={editable && <CustomerStatus companyId={company.id} customer={customer} />}
      />
      {!customer.is_active && (
        <Notice>This customer is inactive and will not be offered on new documents.</Notice>
      )}
      <CustomerForm companyId={company.id} customer={customer} editable={editable} />
      {can(company, 'payments.view') && (
        <CustomerAccount company={company} customerId={customer.id} />
      )}
      {can(company, 'quotations.view') && (
        <CustomerQuotations companyId={company.id} customerId={customer.id} />
      )}
      {can(company, 'invoices.view') && (
        <CustomerInvoices companyId={company.id} customerId={customer.id} />
      )}
      {can(company, 'payments.view') && (
        <CustomerPayments companyId={company.id} customerId={customer.id} />
      )}
    </>
  )
}

function CustomerStatus({ companyId, customer }: { companyId: string; customer: Customer }) {
  const save = useSaveCustomer(companyId, customer.id)
  return (
    <div className="text-right">
      <Button
        variant="outline"
        disabled={save.isPending}
        onClick={() => save.mutate({ is_active: !customer.is_active })}
      >
        {customer.is_active ? 'Deactivate customer' : 'Activate customer'}
      </Button>
      {save.error && (
        <p role="alert" className="mt-1 text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
    </div>
  )
}
