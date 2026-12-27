import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useUser } from '@/features/auth/auth-context'
import { useCompanies, useCreateCompany } from '@/features/companies/use-companies'
import { errorMessage } from '@/lib/api'

export function CompaniesPage() {
  const user = useUser()
  const { data, error, isPending, refetch } = useCompanies()
  const [adding, setAdding] = useState(false)

  return (
    <>
      <PageHeader
        title="Companies"
        description="Each company keeps its own details, employees and records."
        action={
          user.is_super_admin && <Button onClick={() => setAdding(true)}>Add company</Button>
        }
      />
      {error && (
        <Notice tone="problem">
          <p>Companies could not be loaded. {errorMessage(error)}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={() => refetch()}>
            Try again
          </Button>
        </Notice>
      )}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading companies" />}
      {data?.length === 0 && (
        <Notice>You do not have access to a company yet. Ask your administrator to add you.</Notice>
      )}
      {data && data.length > 0 && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Company</TableHead>
                <TableHead>Your role</TableHead>
                <TableHead>Details still to add</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((company) => (
                <TableRow key={company.id}>
                  <TableCell className="whitespace-nowrap">
                    <Link
                      to={`/companies/${company.id}`}
                      className="font-medium text-primary underline-offset-2 hover:underline"
                    >
                      {company.name}
                    </Link>{' '}
                    {!company.is_active && <Badge>Inactive</Badge>}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">{company.role}</TableCell>
                  <TableCell className="min-w-56 text-muted-foreground">
                    {company.missing_details.join(', ') || 'None'}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      <Dialog open={adding} onClose={() => setAdding(false)} title="Add company">
        <AddCompany />
      </Dialog>
    </>
  )
}

function AddCompany() {
  const navigate = useNavigate()
  const create = useCreateCompany()
  const [name, setName] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate(name, { onSuccess: (company) => navigate(`/companies/${company.id}`) })
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="Company name" error={create.error ? errorMessage(create.error) : undefined}>
        <Input value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
      </Field>
      <Button type="submit" disabled={!name.trim() || create.isPending}>
        Add company
      </Button>
    </form>
  )
}
