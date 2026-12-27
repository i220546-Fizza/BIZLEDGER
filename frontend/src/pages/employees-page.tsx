import { useState } from 'react'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { ActivityList } from '@/features/activity/activity-list'
import { useUser } from '@/features/auth/auth-context'
import { useCompanySelection } from '@/features/companies/company-context'
import { can } from '@/features/companies/use-companies'
import { AccountList } from '@/features/employees/account-list'
import { EmployeeList } from '@/features/employees/employee-list'
import { cn } from '@/lib/utils'

export function EmployeesPage() {
  const user = useUser()
  const { selected } = useCompanySelection()
  const [view, setView] = useState<'people' | 'activity'>('people')

  const seesAll = !selected && user.is_super_admin
  const seesPeople = seesAll || can(selected, 'employees.view')
  const seesActivity = seesAll || can(selected, 'audit.view')

  return (
    <>
      <PageHeader title="Employees" description={selected?.name ?? 'All companies'} />
      {!selected && !seesAll && <Notice>Choose a company at the top to see its employees.</Notice>}
      {selected && !seesPeople && <Notice>Your role does not include the employee list.</Notice>}
      {seesPeople && seesActivity && (
        <div className="mb-5 flex gap-5 border-b" role="group" aria-label="View">
          <ViewButton active={view === 'people'} onClick={() => setView('people')}>
            {seesAll ? 'Accounts' : 'People'}
          </ViewButton>
          <ViewButton active={view === 'activity'} onClick={() => setView('activity')}>
            Activity
          </ViewButton>
        </div>
      )}
      {seesActivity && view === 'activity' ? (
        <ActivityList companyId={selected?.id ?? null} />
      ) : seesAll ? (
        <AccountList />
      ) : (
        selected && seesPeople && <EmployeeList key={selected.id} company={selected} />
      )}
    </>
  )
}

function ViewButton({
  active,
  onClick,
  children,
}: {
  active: boolean
  onClick: () => void
  children: string
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        '-mb-px border-b-2 px-0.5 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring',
        active
          ? 'border-primary font-medium text-primary'
          : 'border-transparent text-muted-foreground hover:text-foreground',
      )}
    >
      {children}
    </button>
  )
}
