import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { NativeSelect } from '@/components/ui/input'
import { useCompanySelection } from '@/features/companies/company-context'
import { can } from '@/features/companies/use-companies'
import { ReportView } from '@/features/reports/report-view'
import { REPORTS } from '@/features/reports/use-report'
import { useSearchParams } from 'react-router'

export function ReportsPage() {
  const { companies, selected, isPending } = useCompanySelection()
  const [params, setParams] = useSearchParams()
  // Without a chosen company, only the report that compares them makes sense.
  const mayCompare = companies.some((company) => can(company, 'reports.view'))
  const allowed = selected ? can(selected, 'reports.view') : mayCompare
  const asked = params.get('report') ?? ''
  const name = !selected ? 'company-sales' : asked in REPORTS ? asked : 'monthly-sales'

  return (
    <>
      <PageHeader title="Reports" description={selected?.name ?? 'All companies'} />
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading" />}
      {!isPending && !allowed && <Notice>Your role does not include reports.</Notice>}
      {allowed && !selected && (
        <Notice>Choose a company at the top for its other reports.</Notice>
      )}
      {allowed && (
        <ReportView
          path={
            name === 'company-sales'
              ? '/reports/company-sales'
              : `/companies/${selected?.id}/reports/${name}`
          }
        >
          {selected && (
            <NativeSelect
              aria-label="Report"
              className="w-auto"
              value={name}
              onChange={(event) =>
                setParams(
                  (old) => {
                    const next = new URLSearchParams(old)
                    next.set('report', event.target.value)
                    return next
                  },
                  { replace: true },
                )
              }
            >
              {Object.entries(REPORTS).map(([value, text]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </NativeSelect>
          )}
        </ReportView>
      )}
    </>
  )
}
