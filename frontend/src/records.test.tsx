import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { formatMoney } from '@/lib/money'
import { apiError, EVERFINE, HASHIR, renderApp } from '@/test/render-app'

const CUSTOMER = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0d01',
  name: 'Test Customer',
  business_name: null,
  contact_person: null,
  email: null,
  phone: '111',
  billing_address: null,
  shipping_address: null,
  ntn: null,
  strn: null,
  notes: null,
  is_active: true,
}
const BAGS = { id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0e01', name: 'Bags' }
const PRODUCT = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0f01',
  kind: 'product',
  name: 'Test Bag',
  sku: null,
  description: null,
  category: BAGS,
  unit: 'pcs',
  default_price: '1250.50',
  tax_category: 'standard',
  is_active: true,
}
const base = `/companies/${EVERFINE.id}`
const customers = `${base}/customers`
const products = `${base}/products`
const page = (items: unknown[], total = items.length) => ({ status: 200, body: { items, total } })

beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

it('formats money without losing digits', () => {
  expect(formatMoney('999999999999.99')).toBe('999,999,999,999.99')
  expect(formatMoney('0.50')).toBe('0.50')
  expect(formatMoney('1000')).toBe('1,000.00')
})

describe('customers', () => {
  it('asks for a company first', async () => {
    localStorage.clear()
    renderApp('/customers')
    expect(await screen.findByText(/Choose a company at the top/)).toBeInTheDocument()
  })

  it('searches after typing stops and pages through results', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/customers', {
      [`GET ${customers}?status=active&page=1`]: page([CUSTOMER], 30),
      [`GET ${customers}?status=active&page=2`]: page([{ ...CUSTOMER, name: 'Second Page' }], 30),
      [`GET ${customers}?search=ali&status=active&page=1`]: page([]),
    })
    await screen.findByRole('link', { name: 'Test Customer' })
    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByRole('link', { name: 'Second Page' })).toBeInTheDocument()

    // A search starts again from the first page.
    await user.type(screen.getByLabelText('Search customers'), 'ali')
    expect(await screen.findByText('No customers match')).toBeInTheDocument()
    expect(calls.filter(({ route }) => route.includes('search='))).toHaveLength(1)
  })

  it('adds a customer and opens it', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/customers/new', {
      [`POST ${customers}`]: { status: 201, body: CUSTOMER },
    })
    await user.type(await screen.findByLabelText('Customer name'), 'Test Customer')
    await user.type(screen.getByLabelText('Email'), 'nope')
    await user.click(screen.getByRole('button', { name: 'Add customer' }))
    expect(await screen.findByText('Enter a valid email address.')).toBeInTheDocument()
    await user.clear(screen.getByLabelText('Email'))
    await user.click(screen.getByRole('button', { name: 'Add customer' }))

    expect(await screen.findByRole('heading', { name: 'Test Customer' })).toBeInTheDocument()
    const sent = calls.find(({ route }) => route === `POST ${customers}`)
    expect(sent?.body).toMatchObject({ name: 'Test Customer', email: '' })
  })

  it('is read-only for a viewer', async () => {
    localStorage.setItem('bizledger.company', HASHIR.id)
    const url = `/companies/${HASHIR.id}/customers/${CUSTOMER.id}`
    renderApp(`/customers/${CUSTOMER.id}`, { [`GET ${url}`]: { status: 200, body: CUSTOMER } })
    expect(await screen.findByLabelText('Customer name')).toBeDisabled()
    expect(screen.queryByRole('button', { name: /Deactivate/ })).not.toBeInTheDocument()
  })
})

describe('products', () => {
  const catalogue = {
    [`GET ${base}/categories`]: { status: 200, body: [BAGS] },
    [`GET ${products}?status=active&page=1`]: page([PRODUCT]),
  }

  it('lists prices and changes only the edited field', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/products', {
      ...catalogue,
      [`PATCH ${products}/${PRODUCT.id}`]: { status: 200, body: PRODUCT },
    })
    expect(await screen.findByText('1,250.50')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Edit Test Bag' }))
    const price = screen.getByLabelText('Default price')
    await user.clear(price)
    await user.type(price, '1.234')
    await user.click(screen.getByRole('button', { name: 'Save product' }))
    expect(await screen.findByText(/Enter an amount/)).toBeInTheDocument()

    await user.clear(price)
    await user.type(price, '2,000')
    await user.click(screen.getByRole('button', { name: 'Save product' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(calls).toContainEqual({
      route: `PATCH ${products}/${PRODUCT.id}`,
      body: { default_price: '2000' },
    })
  })

  it('shows why a category cannot be deleted', async () => {
    const user = userEvent.setup()
    renderApp('/products', {
      ...catalogue,
      [`DELETE ${base}/categories/${BAGS.id}`]: apiError(409, 'Products still use this category.'),
    })
    await screen.findByText('Test Bag')
    await user.click(screen.getByRole('button', { name: 'Categories' }))
    await user.click(await screen.findByRole('button', { name: 'Delete Bags' }))
    const dialog = screen.getByRole('dialog')
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('still use this category')
  })
})
