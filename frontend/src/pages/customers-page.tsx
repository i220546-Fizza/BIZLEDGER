import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { useCustomers } from '@/features/customers/use-customers'
import { Pagination, SearchBox, StatusFilter } from '@/features/records/list-controls'
import { useListParams } from '@/features/records/use-list-params'
import { errorMessage } from '@/lib/api'

export function CustomersPage() {
  return (
    <CompanyRequired title="Customers" permission="customers.view">
      {(company) => <CustomerList key={company.id} company={company} />}
    </CompanyRequired>
  )
}

function CustomerList({ company }: { company: CompanySummary }) {
  const { search, status, page, setFilter, setPage } = useListParams()
  const { data, error, isPending } = useCustomers(company.id, { search, status, page })
  const isFiltered = search !== '' || status !== 'active'

  return (
    <>
      <PageHeader
        title="Customers"
        description={company.name}
        action={
          can(company, 'customers.manage') && (
            <Button asChild>
              <Link to="/customers/new">Add customer</Link>
            </Button>
          )
        }
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <SearchBox
          label="Search customers"
          value={search}
          onChange={(value) => setFilter('search', value)}
        />
        <StatusFilter value={status} onChange={(value) => setFilter('status', value)} />
      </div>
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading customers" />}
      {data && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Customer</TableHead>
                <TableHead>Contact</TableHead>
                <TableHead>Phone</TableHead>
                <TableHead>NTN</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((customer) => (
                <TableRow key={customer.id}>
                  <TableCell>
                    <Link
                      to={`/customers/${customer.id}`}
                      className="font-medium text-primary underline-offset-2 hover:underline"
                    >
                      {customer.name}
                    </Link>{' '}
                    {!customer.is_active && <Badge>Inactive</Badge>}
                    <span className="block text-muted-foreground">{customer.business_name}</span>
                  </TableCell>
                  <TableCell>
                    <span className="block">{customer.contact_person}</span>
                    <span className="text-muted-foreground">{customer.email}</span>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">{customer.phone}</TableCell>
                  <TableCell className="whitespace-nowrap">{customer.ntn}</TableCell>
                </TableRow>
              ))}
              {data.items.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4} className="py-10 text-center text-muted-foreground">
                    {isFiltered ? 'No customers match' : 'No customers yet'}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      )}
      {data && <Pagination page={page} total={data.total} onChange={setPage} />}
    </>
  )
}
