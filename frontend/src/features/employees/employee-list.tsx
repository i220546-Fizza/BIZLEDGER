import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useUser } from '@/features/auth/auth-context'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { errorMessage } from '@/lib/api'
import { AccountStatus } from './account-status'
import { AddEmployee } from './add-employee'
import { ManageEmployee } from './manage-employee'
import { useEmployees, type Employee } from './use-employees'

export function EmployeeList({ company }: { company: CompanySummary }) {
  const me = useUser()
  const { data, error, isPending } = useEmployees(company.id)
  const [adding, setAdding] = useState(false)
  const [managing, setManaging] = useState<Employee | null>(null)
  const canManage = can(company, 'employees.manage')

  return (
    <section aria-label={`Employees of ${company.name}`}>
      {canManage && (
        <Button className="mb-4" onClick={() => setAdding(true)}>
          Add employee
        </Button>
      )}
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading employees" />}
      {data && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Role</TableHead>
                <TableHead>Status</TableHead>
                {canManage && (
                  <TableHead>
                    <span className="sr-only">Actions</span>
                  </TableHead>
                )}
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((employee) => (
                <TableRow key={employee.id}>
                  <TableCell>
                    <span className="block font-medium">{employee.full_name}</span>
                    <span className="text-muted-foreground">{employee.email}</span>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">{employee.role_name}</TableCell>
                  <TableCell>
                    <AccountStatus
                      status={employee.account_status}
                      hasAccess={employee.is_active}
                    />
                  </TableCell>
                  {canManage && (
                    <TableCell className="text-right">
                      {employee.user_id === me.id ? (
                        <span className="text-muted-foreground">You</span>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          aria-label={`Manage ${employee.full_name}`}
                          onClick={() => setManaging(employee)}
                        >
                          Manage
                        </Button>
                      )}
                    </TableCell>
                  )}
                </TableRow>
              ))}
              {data.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4} className="py-10 text-center text-muted-foreground">
                    No employees yet
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      )}
      <Dialog
        open={adding}
        onClose={() => setAdding(false)}
        title="Add employee"
        description={`Gives this person a role in ${company.name}.`}
      >
        <AddEmployee companyId={company.id} />
      </Dialog>
      <Dialog
        open={managing !== null}
        onClose={() => setManaging(null)}
        title={managing?.full_name ?? ''}
        description={managing?.email}
      >
        {managing && (
          <ManageEmployee
            companyId={company.id}
            employee={managing}
            onDone={() => setManaging(null)}
          />
        )}
      </Dialog>
    </section>
  )
}
