import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { useCompanySelection } from '@/features/companies/company-context'
import { Figures } from '@/features/dashboard/figures'
import { EmptyState, Panel } from '@/features/dashboard/panel'
import { RecentTable } from '@/features/dashboard/recent-table'
import { RevenueFrame } from '@/features/dashboard/revenue-frame'

export function DashboardPage() {
  const { selected } = useCompanySelection()
  return (
    <>
      <PageHeader title="Dashboard" description={selected?.name ?? 'All companies'} />
      <Notice>
        There are no figures to show yet. Invoices, quotations and payments are added in Milestones
        4 to 6, and this page will read its figures from those records.
      </Notice>
      <div className="space-y-6">
        <Figures />
        <div className="grid gap-6 xl:grid-cols-3">
          <Panel title="Monthly revenue" className="xl:col-span-2">
            <RevenueFrame />
          </Panel>
          <Panel title="Top customers">
            <EmptyState>Customers with the highest sales will be listed here.</EmptyState>
          </Panel>
        </div>
        <div className="grid gap-6 xl:grid-cols-2">
          <RecentTable
            title="Recent invoices"
            columns={['Invoice', 'Customer', 'Status', 'Amount']}
            empty="No invoices yet"
          />
          <RecentTable
            title="Recent payments"
            columns={['Date', 'Customer', 'Method', 'Amount']}
            empty="No payments yet"
          />
        </div>
      </div>
    </>
  )
}
