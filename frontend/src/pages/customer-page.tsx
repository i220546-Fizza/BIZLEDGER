import { ArrowLeftIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { CustomerForm } from '@/features/customers/customer-form'
import { useCustomer, useSaveCustomer, type Customer } from '@/features/customers/use-customers'
import { errorMessage } from '@/lib/api'

/** One customer, or the form for a new one when the address has no id. */
export function CustomerPage() {
  const { customerId } = useParams()
  const permission = customerId ? 'customers.view' : 'customers.manage'
  return (
    <CompanyRequired title={customerId ? 'Customer' : 'Add customer'} permission={permission}>
      {(company) => (
        <>
          <Link
            to="/customers"
            className="mb-3 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
          >
            <ArrowLeftIcon className="size-4" aria-hidden />
            Customers
          </Link>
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
      <section aria-labelledby="history" className="mt-6 max-w-3xl rounded-lg border bg-muted p-5">
        <h2 id="history" className="text-sm font-semibold">
          Invoices, payments and balance
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Not built yet. This customer's documents and ledger are added with invoices, quotations
          and payments in Milestones 4 to 6.
        </p>
      </section>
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
