import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { useCompanySelection } from '@/features/companies/company-context'
import { can } from '@/features/companies/use-companies'
import { Figures } from '@/features/dashboard/figures'
import { EmptyState, Panel } from '@/features/dashboard/panel'
import { RecentInvoices, TopCustomers } from '@/features/dashboard/recent-invoices'
import { SalesChart } from '@/features/dashboard/sales-chart'
import { useDashboard } from '@/features/dashboard/use-dashboard'
import { errorMessage } from '@/lib/api'

export function DashboardPage() {
  const { selected, isPending: isChoosing } = useCompanySelection()
  const allowed = !selected || can(selected, 'invoices.view')
  const { data, error, isPending } = useDashboard(selected?.id ?? null, !isChoosing && allowed)

  return (
    <>
      <PageHeader title="Dashboard" description={selected?.name ?? 'All companies'} />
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
            <Panel title="Recent payments">
              <EmptyState>Not built yet. Payments are added in Milestone 6.</EmptyState>
            </Panel>
          </div>
        </div>
      )}
    </>
  )
}
