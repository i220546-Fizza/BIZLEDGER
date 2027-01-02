import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { addDays, today } from '@/lib/dates'
import { apiError, EMPTY_DASHBOARD, EVERFINE, HASHIR, renderApp } from '@/test/render-app'

const ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f2a01'
const INVOICE_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f1a01'
const base = `/companies/${EVERFINE.id}`
const one = `${base}/quotations/${ID}`

const DRAFT = {
  id: ID,
  kind: 'sales_tax',
  status: 'draft',
  number: null,
  customer_id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0d01',
  customer_name: 'Test Buyer',
  issue_date: '2026-01-05',
  valid_until: '2026-01-20',
  subtotal: '1000.00',
  discount_total: '0.00',
  tax_total: '100.00',
  total: '1100.00',
  version: 2,
  is_final: false,
  prices_include_tax: false,
  terms: 'Half in advance',
  notes: null,
  buyer: { name: 'Test Buyer', address: null, ntn: null, strn: null },
  accepted_on: null,
  po_number: null,
  reject_reason: null,
  items: [
    {
      id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f2b01',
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
    },
  ],
  invoice: null,
}
const SENT = {
  ...DRAFT,
  status: 'sent',
  number: 'QT-5',
  is_final: true,
  issue_date: today(),
  valid_until: addDays(today(), 10),
}
const ACCEPTED = { ...SENT, status: 'accepted', accepted_on: today() }
const SETTINGS = {
  accent_color: '#404040',
  show_amount_in_words: false,
  invoice_note: null,
  prices_include_tax: false,
  payment_terms: null,
  due_days: null,
  quotation_terms: 'Our usual terms',
  quotation_valid_days: 14,
}
const ok = (body: unknown) => ({ status: 200, body })
const shown = (quotation: object) => ({
  [`GET ${one}`]: ok(quotation),
  [`GET ${one}/history`]: ok({ entries: [] }),
})

beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

describe('writing a quotation', () => {
  it('starts with the usual terms and moves the valid-until date along', async () => {
    const user = userEvent.setup()
    renderApp('/quotations/new', { [`GET ${base}/settings/documents`]: ok(SETTINGS) })

    expect(await screen.findByLabelText(/Terms and conditions/)).toHaveValue('Our usual terms')
    expect(screen.getByLabelText('Valid until')).toHaveValue(addDays(today(), 14))
    const date = screen.getByLabelText('Quotation date')
    await user.clear(date)
    await user.type(date, '2026-12-20')
    expect(screen.getByLabelText('Valid until')).toHaveValue('2027-01-03')
  })

  it('refuses a valid-until date before the quotation date, and sends changes', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/quotations/${ID}/edit`, {
      [`GET ${base}/settings/documents`]: ok(SETTINGS),
      [`POST ${base}/quotations/calculate`]: ok({ ...DRAFT, items: [] }),
      [`PUT ${one}`]: ok({ ...DRAFT, version: 3 }),
      ...shown(DRAFT),
    })

    const until = await screen.findByLabelText('Valid until')
    await user.clear(until)
    await user.type(until, '2026-01-01')
    await user.click(screen.getByRole('button', { name: 'Save draft' }))
    expect(await screen.findByText(/cannot be before the quotation date/)).toBeInTheDocument()

    await user.clear(until)
    await user.type(until, '2026-02-01')
    await user.click(screen.getByRole('button', { name: 'Save draft' }))
    expect(await screen.findByRole('heading', { name: 'Draft quotation' })).toBeInTheDocument()
    expect(calls.find(({ route }) => route === `PUT ${one}`)?.body).toMatchObject({
      version: 2,
      valid_until: '2026-02-01',
      terms: 'Half in advance',
    })
  })
})

describe('a quotation', () => {
  it('is issued after a confirmation', async () => {
    const user = userEvent.setup()
    let current: object = DRAFT
    const { calls } = renderApp(`/quotations/${ID}`, {
      ...shown(DRAFT),
      [`GET ${one}`]: () => ok(current),
      [`POST ${one}/issue`]: () => {
        current = SENT
        return ok(SENT)
      },
    })

    await user.click(await screen.findByRole('button', { name: 'Issue quotation' }))
    const dialog = await screen.findByRole('dialog', { name: 'Issue this quotation?' })
    await user.click(within(dialog).getByRole('button', { name: 'Issue quotation' }))

    expect(await screen.findByRole('heading', { name: 'QT-5' })).toBeInTheDocument()
    expect(calls.find(({ route }) => route.endsWith('/issue'))?.body).toEqual({ version: 2 })
    expect(screen.queryByRole('link', { name: 'Edit' })).not.toBeInTheDocument()
  })

  it('records acceptance with a date and an order number', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/quotations/${ID}`, {
      ...shown(SENT),
      [`POST ${one}/accept`]: ok(ACCEPTED),
    })

    await user.click(await screen.findByRole('button', { name: 'Mark as accepted' }))
    const dialog = await screen.findByRole('dialog', { name: 'Record acceptance' })
    await user.type(within(dialog).getByLabelText(/PO number/), 'PO-9')
    await user.click(within(dialog).getByRole('button', { name: 'Mark as accepted' }))

    await waitFor(() =>
      expect(calls.find(({ route }) => route.endsWith('/accept'))?.body).toEqual({
        version: 2,
        accepted_on: today(),
        po_number: 'PO-9',
      }),
    )
  })

  it('shows why a conversion was refused', async () => {
    const user = userEvent.setup()
    renderApp(`/quotations/${ID}`, {
      ...shown(ACCEPTED),
      [`POST ${one}/convert`]: apiError(409, 'This quotation was already converted.'),
    })

    await user.click(await screen.findByRole('button', { name: 'Convert to sales tax invoice' }))
    const dialog = await screen.findByRole('dialog', { name: 'Convert to a sales tax invoice?' })
    await user.click(within(dialog).getByRole('button', { name: 'Convert to sales tax invoice' }))
    expect(await within(dialog).findByText('This quotation was already converted.')).toBeVisible()
  })

  it('links to its invoice once converted, and cannot be converted again', async () => {
    const invoice = { id: INVOICE_ID, number: 'ST-7' }
    renderApp(`/quotations/${ID}`, shown({ ...ACCEPTED, status: 'converted', invoice }))

    const link = await screen.findByRole('link', { name: 'ST-7' })
    expect(link).toHaveAttribute('href', `/invoices/${INVOICE_ID}`)
    expect(screen.queryByRole('button', { name: 'Convert to sales tax invoice' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Undo the answer' })).not.toBeInTheDocument()
  })

  it('offers no changes to a viewer', async () => {
    localStorage.setItem('bizledger.company', HASHIR.id)
    const path = `/companies/${HASHIR.id}/quotations/${ID}`
    renderApp(`/quotations/${ID}`, {
      [`GET ${path}`]: ok(ACCEPTED),
      [`GET ${path}/history`]: ok({ entries: [] }),
    })
    expect(await screen.findByRole('heading', { name: 'QT-5' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'View PDF' })).toBeInTheDocument()
    for (const name of ['Convert to sales tax invoice', 'Duplicate', 'Undo the answer']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    }
  })
})

it('filters the list through the address', async () => {
  renderApp('/quotations?status=expired', {
    [`GET ${base}/quotations?status=expired&page=1`]: ok({
      items: [{ ...SENT, status: 'expired' }],
      total: 1,
    }),
  })
  expect(await screen.findByRole('link', { name: 'QT-5' })).toBeInTheDocument()
  expect(screen.getByLabelText('Status')).toHaveValue('expired')
})

it('counts quotations on the dashboard', async () => {
  const quotations = { issued: 47, open: 21, accepted: 13, rejected: 8, expired: 5 }
  renderApp('/', {
    [`GET /dashboard?company_id=${EVERFINE.id}`]: ok({ ...EMPTY_DASHBOARD, quotations }),
  })
  expect(await screen.findByText('47')).toBeInTheDocument()
  expect(screen.getByText('13')).toBeInTheDocument()
})
