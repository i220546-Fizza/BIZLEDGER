import { useState } from 'react'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { NativeSelect } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { CompanyRequired } from '@/features/companies/company-required'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { CategoryManager } from '@/features/products/category-manager'
import { ProductForm } from '@/features/products/product-form'
import {
  KINDS,
  TAX_CATEGORIES,
  useCategories,
  useProducts,
  type Product,
} from '@/features/products/use-products'
import { Pagination, SearchBox, StatusFilter } from '@/features/records/list-controls'
import { useListParams } from '@/features/records/use-list-params'
import { errorMessage } from '@/lib/api'
import { formatMoney } from '@/lib/money'

const TITLE = 'Products & Services'

export function ProductsPage() {
  return (
    <CompanyRequired title={TITLE} permission="products.view">
      {(company) => <ProductList key={company.id} company={company} />}
    </CompanyRequired>
  )
}

type OpenDialog = 'add' | 'categories' | Product | null

function ProductList({ company }: { company: CompanySummary }) {
  const { search, status, category, page, setFilter, setPage } = useListParams()
  const categories = useCategories(company.id)
  // A category chosen in another company means nothing here.
  const category_id = categories.data?.find(({ id }) => id === category)?.id ?? ''
  const { data, error, isPending } = useProducts(company.id, { search, status, category_id, page })
  const [dialog, setDialog] = useState<OpenDialog>(null)
  const canManage = can(company, 'products.manage')
  const isFiltered = search !== '' || category_id !== '' || status !== 'active'
  const editing = dialog !== null && typeof dialog === 'object' ? dialog : undefined
  const close = () => setDialog(null)

  return (
    <>
      <PageHeader
        title={TITLE}
        description={company.name}
        action={
          canManage && (
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setDialog('categories')}>
                Categories
              </Button>
              <Button onClick={() => setDialog('add')}>Add product</Button>
            </div>
          )
        }
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <SearchBox
          label="Search products"
          value={search}
          onChange={(value) => setFilter('search', value)}
        />
        <NativeSelect
          aria-label="Category"
          className="w-auto max-w-full"
          value={category_id}
          onChange={(event) => setFilter('category', event.target.value)}
        >
          <option value="">All categories</option>
          {categories.data?.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </NativeSelect>
        <StatusFilter value={status} onChange={(value) => setFilter('status', value)} />
      </div>
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading products" />}
      {data && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Category</TableHead>
                <TableHead>Tax</TableHead>
                <TableHead className="text-right">Default price</TableHead>
                {canManage && (
                  <TableHead>
                    <span className="sr-only">Actions</span>
                  </TableHead>
                )}
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((product) => (
                <TableRow key={product.id}>
                  <TableCell className="min-w-44">
                    <span className="font-medium">{product.name}</span>{' '}
                    {!product.is_active && <Badge>Inactive</Badge>}
                    <span className="block text-muted-foreground">{product.sku}</span>
                  </TableCell>
                  <TableCell>{KINDS[product.kind]}</TableCell>
                  <TableCell>{product.category?.name}</TableCell>
                  <TableCell className="whitespace-nowrap">
                    {TAX_CATEGORIES[product.tax_category]}
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap tabular-nums">
                    {product.default_price === null ? (
                      <span className="text-muted-foreground">No set price</span>
                    ) : (
                      formatMoney(product.default_price)
                    )}
                    {product.default_price !== null && product.unit && (
                      <span className="block text-muted-foreground">per {product.unit}</span>
                    )}
                  </TableCell>
                  {canManage && (
                    <TableCell className="text-right">
                      <Button
                        variant="outline"
                        size="sm"
                        aria-label={`Edit ${product.name}`}
                        onClick={() => setDialog(product)}
                      >
                        Edit
                      </Button>
                    </TableCell>
                  )}
                </TableRow>
              ))}
              {data.items.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">
                    {isFiltered ? 'No products match' : 'No products or services yet'}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      )}
      {data && <Pagination page={page} total={data.total} onChange={setPage} />}
      <Dialog
        open={dialog === 'add' || editing !== undefined}
        onClose={close}
        title={editing ? 'Edit product or service' : 'Add product or service'}
      >
        <ProductForm
          companyId={company.id}
          categories={categories.data ?? []}
          product={editing}
          onDone={close}
        />
      </Dialog>
      <Dialog
        open={dialog === 'categories'}
        onClose={close}
        title="Categories"
        description="A category can be deleted once no product uses it."
      >
        <CategoryManager companyId={company.id} categories={categories.data ?? []} />
      </Dialog>
    </>
  )
}
