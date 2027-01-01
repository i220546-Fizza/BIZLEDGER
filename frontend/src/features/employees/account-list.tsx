import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useUser } from '@/features/auth/auth-context'
import { errorMessage } from '@/lib/api'
import { AccountStatus } from './account-status'
import { useAccounts, useSetAccountActive } from './use-employees'

/** Every account in the system. Super admins only. */
export function AccountList() {
  const me = useUser()
  const { data, error, isPending } = useAccounts()
  const setActive = useSetAccountActive()
  const problem = error ?? setActive.error

  return (
    <section aria-label="All accounts">
      <p className="mb-4 max-w-prose text-sm text-muted-foreground">
        Every account. Deactivating one signs the person out and blocks them in all companies. To
        add someone, give a registered person access or change a role, choose a company at the top.
      </p>
      {problem && <Notice tone="problem">{errorMessage(problem)}</Notice>}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading accounts" />}
      {data && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((account) => (
                <TableRow key={account.id}>
                  <TableCell>
                    <span className="block font-medium">
                      {account.full_name}
                      {account.is_super_admin && ' (Super Admin)'}
                    </span>
                    <span className="text-muted-foreground">{account.email}</span>
                  </TableCell>
                  <TableCell>
                    <AccountStatus status={account.status} />
                    {!account.has_company && (
                      <span className="mt-1 block text-xs text-muted-foreground">
                        No company, sees no records
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-right">
                    {account.id === me.id ? (
                      <span className="text-muted-foreground">You</span>
                    ) : (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={setActive.isPending}
                        aria-label={`${account.status === 'deactivated' ? 'Activate' : 'Deactivate'} ${account.full_name}`}
                        onClick={() =>
                          setActive.mutate({
                            id: account.id,
                            is_active: account.status === 'deactivated',
                          })
                        }
                      >
                        {account.status === 'deactivated' ? 'Activate' : 'Deactivate'}
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  )
}
