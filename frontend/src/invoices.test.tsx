import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { addDays } from '@/lib/dates'
import { formatQuantity } from '@/lib/money'
import { apiError, EMPTY_DASHBOARD, EVERFINE, renderApp } from '@/test/render-app'

const ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f1a01'
const ITEM_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f1b01'
const CUSTOMER_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0d01'
const base = `/companies/${EVERFINE.id}`
const one = `${base}/invoices/${ID}`

const DRAFT = {
  id: ID,
  kind: 'sales_tax',
  status: 'draft',
  number: null,
  customer_id: CUSTOMER_ID,
  customer_name: 'Test Buyer',
  issue_date: '2026-01-05',
  due_date: null,
  po_number: null,
  total: '1100.00',
  balance: '1100.00',
  subtotal: '1000.00',
  discount_total: '0.00',
  tax_total: '100.00',
  version: 3,
  is_final: false,
  was_sent: false,
  payment_terms: null,
  notes: null,
  prices_include_tax: false,
  amount_credited: '0.00',
  amount_paid: '0.00',
  buyer: { name: 'Test Buyer', address: null, ntn: null, strn: null },
  items: [
    {
      id: ITEM_ID,
      product_id: null,
      description: 'Test bag',
      quantity: '10.000',
      unit: 'pcs',
      unit_price: '100.00',
      discount: '0.00',
      tax_category: 'standard',
      tax_rate: '10.000',
      net_amount: '1000.00',
      tax_amount: '100.00',
      gross_amount: '1100.00',
      quantity_credited: '0.000',
    },
  ],
  credit_notes: [],
  quotation: null,
  corrects: null,
  corrected_by: [],
  cancel_reason: null,
  blockers: [],
  reminders: [],
}
const APPROVED = { ...DRAFT, status: 'approved', number: 'ST-7', is_final: true, version: 4 }
const SETTINGS = {
  accent_color: '#404040',
  show_amount_in_words: false,
  invoice_note: null,
  prices_include_tax: false,
  payment_terms: '30 days',
  due_days: 30,
  quotation_terms: null,
  quotation_valid_days: null,
}
const ok = (body: unknown) => ({ status: 200, body })
const shown = (invoice: object) => ({
  [`GET ${one}`]: ok(invoice),
  [`GET ${one}/history`]: ok({ entries: [] }),
})

beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

it('formats quantities and adds days across a month end', () => {
  expect(formatQuantity('1500.500')).toBe('1,500.5')
  expect(formatQuantity('100.000')).toBe('100')
  expect(addDays('2026-12-15', 30)).toBe('2027-01-14')
})

describe('writing a sales tax invoice or cash memo', () => {
  it('sends typed numbers as text and shows totals from the server', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/invoices/new', {
      [`GET ${base}/settings/documents`]: ok(SETTINGS),
      [`GET ${base}/customers?status=active&page=1`]: ok({
        total: 1,
        items: [
          {
            id: CUSTOMER_ID,
            name: 'Test Buyer',
            business_name: null,
            contact_person: null,
            email: null,
            phone: null,
            billing_address: null,
            shipping_address: null,
            ntn: null,
            strn: null,
            notes: null,
            is_active: true,
          },
        ],
      }),
      // Deliberately not what 2 x 1,250.50 comes to: the screen must not calculate.
      [`POST ${base}/invoices/calculate`]: ok({
        subtotal: '7.00',
        discount_total: '0.00',
        tax_total: '1.00',
        total: '8.00',
        items: [],
      }),
      [`POST ${base}/invoices`]: { status: 201, body: DRAFT },
      ...shown(DRAFT),
    })

    await user.click(await screen.findByRole('button', { name: 'Save draft' }))
    expect(await screen.findByText('Choose a customer.')).toBeInTheDocument()
    expect(screen.getByText('Describe the item.')).toBeInTheDocument()

    await user.click(screen.getByLabelText('Customer'))
    await user.click(await screen.findByRole('button', { name: 'Test Buyer' }))
    await user.type(screen.getByLabelText('Description'), 'Test bag')
    await user.clear(screen.getByLabelText('Quantity'))
    await user.type(screen.getByLabelText('Quantity'), '2')
    await user.type(screen.getByLabelText('Unit price'), '1,250.50')
    expect(await screen.findByText('8.00')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Save draft' }))
    expect(await screen.findByRole('heading', { name: 'Draft sales tax invoice' })).toBeInTheDocument()
    const sent = calls.find(({ route }) => route === `POST ${base}/invoices`)?.body
    expect(sent).toMatchObject({
      customer_id: CUSTOMER_ID,
      payment_terms: '30 days',
      items: [{ quantity: '2', unit_price: '1250.50', discount: '0', tax_category: 'standard' }],
    })
  })

  it('shows no tax on a cash memo and keeps the version it started from', async () => {
    const user = userEvent.setup()
    const memo = { ...DRAFT, kind: 'non_tax' }
    // An address that does not know the kind leads to the right form.
    const { calls } = renderApp(`/invoices/${ID}/edit`, {
      [`GET ${base}/settings/documents`]: ok(SETTINGS),
      [`POST ${base}/invoices/calculate`]: apiError(409, 'Not now.'),
      [`PUT ${one}`]: apiError(409, 'Someone changed this cash memo.'),
      ...shown(memo),
    })

    expect(await screen.findByRole('link', { name: 'Back to the cash memo' })).toHaveAttribute(
      'href',
      `/cash-memos/${ID}`,
    )
    expect(screen.getByLabelText('Quantity')).toHaveValue('10')
    expect(screen.queryByLabelText('Sales tax')).not.toBeInTheDocument()
    expect(screen.queryByLabelText(/already include sales tax/)).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Save draft' }))
    expect(await screen.findByText('Someone changed this cash memo.')).toBeInTheDocument()
    expect(calls.find(({ route }) => route === `PUT ${one}`)?.body).toMatchObject({
      version: 3,
      kind: 'non_tax',
    })
  })

  it('starts a cash memo without the credit terms of an invoice', async () => {
    renderApp('/cash-memos/new', { [`GET ${base}/settings/documents`]: ok(SETTINGS) })
    expect(await screen.findByLabelText('Memo date')).not.toHaveValue('')
    expect(screen.getByRole('heading', { name: 'New cash memo' })).toBeInTheDocument()
    expect(screen.getByLabelText('Due date (optional)')).toHaveValue('')
    expect(screen.getByLabelText('Payment terms (optional)')).toHaveValue('')
  })
})

describe('a sales tax invoice', () => {
  it('is approved after a confirmation', async () => {
    const user = userEvent.setup()
    let current: object = DRAFT
    const { calls } = renderApp(`/invoices/${ID}`, {
      ...shown(DRAFT),
      [`GET ${one}`]: () => ok(current),
      [`POST ${one}/approve`]: () => {
        current = APPROVED
        return ok(APPROVED)
      },
    })

    await user.click(await screen.findByRole('button', { name: 'Approve' }))
    const dialog = await screen.findByRole('dialog', { name: 'Approve this sales tax invoice?' })
    expect(calls.some(({ route }) => route.endsWith('/approve'))).toBe(false)
    await user.click(within(dialog).getByRole('button', { name: 'Approve' }))

    expect(await screen.findByRole('heading', { name: 'ST-7' })).toBeInTheDocument()
    expect(calls.find(({ route }) => route.endsWith('/approve'))?.body).toEqual({ version: 3 })
    expect(screen.queryByRole('link', { name: 'Edit' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Correct this sales tax invoice' })).toBeInTheDocument()
  })

  it('cannot be approved while details are missing', async () => {
    const blockers = ["Add the company's STRN under Companies before approving."]
    renderApp(`/invoices/${ID}`, shown({ ...DRAFT, blockers }))
    expect(await screen.findByText(/Add the company's STRN/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument()
  })

  it('offers no approval or credit to someone who may only write drafts', async () => {
    const permissions = ['invoices.view', 'invoices.create']
    renderApp(`/invoices/${ID}`, {
      'GET /companies': ok([{ ...EVERFINE, permissions }]),
      ...shown(APPROVED),
    })
    expect(await screen.findByRole('button', { name: 'Duplicate' })).toBeInTheDocument()
    for (const name of ['Approve', 'Correct this sales tax invoice', 'Issue credit note', 'Cancel sales tax invoice']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    }
  })

  it('is credited by quantity, with a reason', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/invoices/${ID}`, {
      ...shown(APPROVED),
      [`POST ${one}/credit-notes`]: { status: 201, body: APPROVED },
    })
    await user.click(await screen.findByRole('button', { name: 'Issue credit note' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'Issue credit note' })
    await user.type(within(dialog).getByLabelText('Test bag'), '4')
    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByLabelText('Reason'), 'Returned')
    await user.click(confirm)

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(calls.find(({ route }) => route.endsWith('/credit-notes'))?.body).toEqual({
      version: 4,
      reason: 'Returned',
      items: [{ invoice_item_id: ITEM_ID, quantity: '4' }],
    })
  })
})

it('lists sales tax invoices and cash memos separately', async () => {
  const user = userEvent.setup()
  const memo = { ...APPROVED, kind: 'non_tax', number: 'NT-3' }
  renderApp('/invoices', {
    [`GET ${base}/invoices?kind=sales_tax&page=1`]: ok({ items: [APPROVED], total: 1 }),
    [`GET ${base}/invoices?status=overdue&kind=sales_tax&page=1`]: ok({ items: [], total: 0 }),
    [`GET ${base}/invoices?kind=non_tax&page=1`]: ok({ items: [memo], total: 1 }),
  })
  expect(await screen.findByRole('link', { name: 'ST-7' })).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Status'), 'overdue')
  expect(await screen.findByText('No sales tax invoices match')).toBeInTheDocument()

  await user.click(screen.getByRole('link', { name: 'Cash memos' }))
  expect(await screen.findByRole('link', { name: 'NT-3' })).toHaveAttribute(
    'href',
    `/cash-memos/${ID}`,
  )
  expect(screen.queryByRole('link', { name: 'ST-7' })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'New cash memo' })).toBeInTheDocument()
})

describe('settings', () => {
  const replies = {
    [`GET ${base}/settings/documents`]: ok(SETTINGS),
    [`GET ${base}/settings/tax-rates`]: ok([]),
    [`GET ${base}/settings/numbering`]: ok([
      { kind: 'sales_tax', prefix: 'ST-', next_number: 1 },
    ]),
  }

  it('adds a tax rate', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/settings', {
      ...replies,
      [`POST ${base}/settings/tax-rates`]: {
        status: 201,
        body: { id: ID, tax_category: 'standard', rate: '10.000', effective_from: '2026-01-01' },
      },
    })
    await user.type(await screen.findByLabelText('Rate (%)'), '101')
    await user.type(screen.getByLabelText('Starts on'), '2026-01-01')
    await user.click(screen.getByRole('button', { name: 'Add rate' }))
    expect(await screen.findByText('Enter 100 or less.')).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Rate (%)'))
    await user.type(screen.getByLabelText('Rate (%)'), '10')
    await user.click(screen.getByRole('button', { name: 'Add rate' }))
    await waitFor(() =>
      expect(calls).toContainEqual({
        route: `POST ${base}/settings/tax-rates`,
        body: { tax_category: 'standard', rate: '10', effective_from: '2026-01-01' },
      }),
    )
  })

  it('shows rates but no forms to someone who cannot change them', async () => {
    renderApp('/settings', {
      ...replies,
      'GET /companies': ok([{ ...EVERFINE, permissions: ['invoices.view'] }]),
    })
    expect(await screen.findByText(/No rates yet/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add rate' })).not.toBeInTheDocument()
    expect(screen.queryByText('Document numbers')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Save settings' })).not.toBeInTheDocument()
  })
})

it('shows dashboard figures exactly as the server sends them', async () => {
  renderApp('/', {
    [`GET /dashboard?company_id=${EVERFINE.id}`]: ok({
      ...EMPTY_DASHBOARD,
      total_sales: '123456789012.34',
      invoices: 3,
      months: [
        { month: '2026-01-01', amount: '0.00' },
        { month: '2026-02-01', amount: '1250.50' },
      ],
    }),
  })
  expect(await screen.findByText('123,456,789,012.34')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'February 2026: 1,250.50' })).toBeInTheDocument()
})

it('opens, prints and downloads on the chosen paper, and remembers the choice', async () => {
  const user = userEvent.setup()
  URL.createObjectURL = vi.fn(() => 'blob:test')
  const saved: string[] = []
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    saved.push(this.download)
  })
  const pdf = (paper: string) => `GET ${one}/pdf?paper=${paper}`
  const { calls, unmount } = renderApp(`/invoices/${ID}`, {
    ...shown(APPROVED),
    [pdf('A4')]: ok('pdf'),
    [pdf('A5')]: ok('pdf'),
  })
  const asked = () => calls.map(({ route }) => route).filter((route) => route.includes('/pdf'))

  await user.click(await screen.findByRole('button', { name: 'Download' }))
  await waitFor(() => expect(saved).toEqual(['ST-7.pdf']))
  await user.selectOptions(screen.getByLabelText('Paper size'), 'A5')
  await user.click(screen.getByRole('button', { name: 'Download' }))
  await waitFor(() => expect(saved).toEqual(['ST-7.pdf', 'ST-7-A5.pdf']))
  await user.click(screen.getByRole('button', { name: 'Print' }))
  await waitFor(() => expect(asked()).toEqual([pdf('A4'), pdf('A5'), pdf('A5')]))

  unmount()
  renderApp(`/invoices/${ID}`, shown(APPROVED))
  expect(await screen.findByLabelText('Paper size')).toHaveValue('A5')
})
