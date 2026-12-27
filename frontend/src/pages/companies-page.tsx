import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useCompanies } from '@/features/companies/use-companies'

export function CompaniesPage() {
  const { data, error, isPending, refetch } = useCompanies()

  return (
    <>
      <PageHeader
        title="Companies"
        description="Each company keeps its own records. Editing company details and uploading logos arrive in Milestone 2."
      />
      {error && (
        <Notice tone="problem">
          <p>Companies could not be loaded. {error.message}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={() => refetch()}>
            Try again
          </Button>
        </Notice>
      )}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading companies" />}
      {data?.length === 0 && (
        <Notice>
          No companies in the database. Run the seed command from the README to add them.
        </Notice>
      )}
      {data && data.length > 0 && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Company</TableHead>
                <TableHead>Details still to add</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((company) => (
                <TableRow key={company.id}>
                  <TableCell className="font-medium whitespace-nowrap">{company.name}</TableCell>
                  <TableCell className="text-muted-foreground">
                    {company.missing_details.join(', ') || 'None'}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </>
  )
}
