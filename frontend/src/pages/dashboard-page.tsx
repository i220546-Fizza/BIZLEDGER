import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { useUser } from '@/features/auth/auth-context'
import { useCompanySelection } from '@/features/companies/company-context'
import { can } from '@/features/companies/use-companies'
import { Figures } from '@/features/dashboard/figures'
import { Panel } from '@/features/dashboard/panel'
import { RecentInvoices, TopCustomers } from '@/features/dashboard/recent-invoices'
import { RecentPayments } from '@/features/dashboard/recent-payments'
import { SalesChart } from '@/features/dashboard/sales-chart'
import { useDashboard } from '@/features/dashboard/use-dashboard'
import { errorMessage } from '@/lib/api'

export function DashboardPage() {
  const user = useUser()
  const { companies, selected, isPending: isChoosing } = useCompanySelection()
  const allowed = !selected || can(selected, 'invoices.view')
  const { data, error, isPending } = useDashboard(selected?.id ?? null, !isChoosing && allowed)

  if (!isChoosing && companies.length === 0 && !user.is_super_admin) {
    return (
      <>
        <PageHeader title="Dashboard" />
        <NoRecoveryCode />
        <Notice>
          You do not have access to a company yet. Ask the owner or an administrator to add{' '}
          {user.email} under Employees, then reload this page.
        </Notice>
      </>
    )
  }

  return (
    <>
      <PageHeader title="Dashboard" description={selected?.name ?? 'All companies'} />
      <NoRecoveryCode />
      {!allowed && <Notice>Your role does not include sales figures.</Notice>}
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {allowed && isPending && (
        <Skeleton className="h-96" role="status" aria-label="Loading figures" />
      )}
      {allowed && data && (
        <div className="space-y-6">
          <Figures data={data} />
          <div className="grid gap-6 xl:grid-cols-3">
            <Panel title="Monthly sales, excluding tax" className="xl:col-span-2">
              <SalesChart months={data.months} />
            </Panel>
            <TopCustomers customers={data.top_customers} />
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <RecentInvoices invoices={data.recent_invoices} />
            <RecentPayments payments={data.recent_payments} />
          </div>
        </div>
      )}
    </>
  )
}

function NoRecoveryCode() {
  const user = useUser()
  if (user.has_recovery_code) return null
  return (
    <Notice>
      You have no recovery code, so you could not reset a forgotten password yourself.{' '}
      <Link to="/account" className="font-medium underline underline-offset-2">
        Create one now
      </Link>
      .
    </Notice>
  )
}
