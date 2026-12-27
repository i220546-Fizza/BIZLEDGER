import { useCallback, useState } from 'react'
import { Notice } from '@/components/notice'
import { Dialog } from '@/components/ui/dialog'
import { useCustomers, type Customer } from '@/features/customers/use-customers'
import { useProducts, type Product } from '@/features/products/use-products'
import { Pagination, SearchBox } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'
import { formatMoney } from '@/lib/money'

type PickerProps<T> = {
  companyId: string
  open: boolean
  onClose: () => void
  onPick: (record: T) => void
}

export function CustomerPicker({ open, onClose, ...props }: PickerProps<Customer>) {
  return (
    <Dialog open={open} onClose={onClose} title="Choose a customer">
      <CustomerChoices {...props} />
    </Dialog>
  )
}

export function ProductPicker({ open, onClose, ...props }: PickerProps<Product>) {
  return (
    <Dialog open={open} onClose={onClose} title="Choose a product or service">
      <ProductChoices {...props} />
    </Dialog>
  )
}

type ChoicesProps<T> = Pick<PickerProps<T>, 'companyId' | 'onPick'>

function CustomerChoices({ companyId, onPick }: ChoicesProps<Customer>) {
  const { search, page, setSearch, setPage } = useSearch()
  const { data, error } = useCustomers(companyId, { search, status: 'active', page })
  return (
    <>
      <SearchBox label="Search customers" value={search} onChange={setSearch} />
      <Choices
        error={error}
        empty="No active customers match"
        rows={data?.items.map((customer) => ({
          id: customer.id,
          title: customer.business_name ?? customer.name,
          detail: customer.business_name ? customer.name : customer.phone,
          pick: () => onPick(customer),
        }))}
      />
      <Pagination page={page} total={data?.total ?? 0} onChange={setPage} />
    </>
  )
}

function ProductChoices({ companyId, onPick }: ChoicesProps<Product>) {
  const { search, page, setSearch, setPage } = useSearch()
  const filters = { search, status: 'active', category_id: '', page }
  const { data, error } = useProducts(companyId, filters)
  return (
    <>
      <SearchBox label="Search products" value={search} onChange={setSearch} />
      <Choices
        error={error}
        empty="No active products match"
        rows={data?.items.map((product) => ({
          id: product.id,
          title: product.name,
          detail: product.default_price ? formatMoney(product.default_price) : 'No set price',
          pick: () => onPick(product),
        }))}
      />
      <Pagination page={page} total={data?.total ?? 0} onChange={setPage} />
    </>
  )
}

function useSearch() {
  const [{ search, page }, set] = useState({ search: '', page: 1 })
  // Stable, because SearchBox waits for a pause in typing before it calls this.
  const setSearch = useCallback((text: string) => set({ search: text, page: 1 }), [])
  return { search, page, setSearch, setPage: (next: number) => set({ search, page: next }) }
}

function Choices({
  rows,
  error,
  empty,
}: {
  rows?: { id: string; title: string; detail: string | null; pick: () => void }[]
  error: Error | null
  empty: string
}) {
  if (error) return <Notice tone="problem">{errorMessage(error)}</Notice>
  return (
    <ul className="mt-3 max-h-80 divide-y overflow-y-auto rounded-md border">
      {rows?.map(({ id, title, detail, pick }) => (
        <li key={id}>
          <button
            type="button"
            onClick={pick}
            className="w-full px-3 py-2.5 text-left text-sm outline-none hover:bg-accent focus-visible:bg-accent"
          >
            <span className="block font-medium">{title}</span>
            {detail && <span className="block text-muted-foreground">{detail}</span>}
          </button>
        </li>
      ))}
      {rows?.length === 0 && (
        <li className="px-3 py-8 text-center text-sm text-muted-foreground">{empty}</li>
      )}
    </ul>
  )
}
