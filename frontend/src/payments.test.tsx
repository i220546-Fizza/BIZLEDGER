import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { check, fill } from '@/features/payments/allocate'
import { today } from '@/lib/dates'
import { fromCents, toCents } from '@/lib/money'
import { apiError, EMPTY_DASHBOARD, EVERFINE, renderApp } from '@/test/render-app'

const ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f3a01'
const CUSTOMER_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0d01'
const FIRST = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f1a01'
const SECOND = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f1a02'
const base = `/companies/${EVERFINE.id}`
const one = `${base}/payments/${ID}`
const ok = (body: unknown) => ({ status: 200, body })

const invoice = (id: string, number: string, balance: string) => ({
  id,
  kind: 'sales_tax',
  status: 'sent',
  number,
  customer_id: CUSTOMER_ID,
  customer_name: 'Test Buyer',
  issue_date: '2026-01-05',
  due_date: null,
  po_number: null,
  total: '1100.00',
  balance,
})
const PAYMENT = {
  id: ID,
  number: 'RC-4',
  customer_id: CUSTOMER_ID,
  customer_name: 'Test Buyer',
  paid_on: '2026-01-20',
  method: 'cheque',
  reference: 'CHQ-9',
  amount: '1500.00',
  unapplied: '400.00',
  is_void: false,
  version: 2,
  notes: null,
  void_reason: null,
  allocations: [
    { invoice_id: FIRST, invoice_number: 'ST-1', invoice_total: '1100.00', amount: '1100.00' },
  ],
}
const CUSTOMER = {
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
}
const OPEN = `GET ${base}/payments/open-invoices?customer_id=${CUSTOMER_ID}`
const shown = {
  [`GET ${one}`]: ok(PAYMENT),
  [`GET ${one}/history`]: ok({ entries: [] }),
  [`GET ${base}/emails?document_id=${ID}&page=1`]: ok({ items: [], total: 0 }),
}

beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

describe('sharing out a payment', () => {
  const targets = [
    { id: 'a', number: '1', detail: '', available: '0.10' },
    { id: 'b', number: '2', detail: '', available: '9007199254740993.27' },
  ]

  it('adds exactly, beyond what JavaScript numbers can hold', () => {
    expect(fromCents(toCents('9007199254740993.27') + 1n)).toBe('9007199254740993.28')
    expect(fromCents(-5n)).toBe('-0.05')
    expect(toCents('7')).toBe(700n)
  })

  it('fills the oldest first and keeps the rest', () => {
    expect(fill(targets, '0.30')).toEqual({ a: '0.10', b: '0.20' })
    expect(fill(targets, '0.05')).toEqual({ a: '0.05' })
    expect(fill(targets, 'x')).toEqual({})
  })

  it('finds amounts above the balance or the payment', () => {
    expect(check(targets, '1', { a: '0.11' }).errors).toHaveProperty('a')
    expect(check(targets, '1', { a: '-1' }).errors).toHaveProperty('a')
    const over = check(targets, '1', { a: '0.10', b: '1' })
    expect([over.isValid, over.left]).toEqual([false, '-0.10'])
    expect(check(targets, '1', { a: '', b: '0' })).toMatchObject({ isValid: true, allocations: [] })
  })
})

describe('recording a payment', () => {
  const start = {
    [`GET ${base}/customers/${CUSTOMER_ID}`]: ok(CUSTOMER),
    [OPEN]: ok([invoice(FIRST, 'ST-1', '1100.00'), invoice(SECOND, 'ST-2', '600.00')]),
  }

  it('shares the amount out and sends text amounts', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/payments/new?customer=${CUSTOMER_ID}`, {
      ...start,
      ...shown,
      [`POST ${base}/payments`]: { status: 201, body: PAYMENT },
    })

    await user.type(await screen.findByLabelText('Amount received'), '1,500')
    expect(await screen.findByLabelText('Amount for ST-1')).toHaveValue('1100.00')
    const second = screen.getByLabelText('Amount for ST-2')
    expect(second).toHaveValue('400.00')
    await user.clear(second)
    await user.type(second, '500')
    expect(screen.getByRole('button', { name: 'Record payment' })).toBeDisabled()
    await user.clear(second)
    await user.type(second, '300')
    await user.click(screen.getByRole('button', { name: 'Record payment' }))

    expect(await screen.findByRole('heading', { name: 'RC-4' })).toBeInTheDocument()
    expect(calls.find(({ route }) => route === `POST ${base}/payments`)?.body).toMatchObject({
      customer_id: CUSTOMER_ID,
      amount: '1500',
      paid_on: today(),
      method: 'bank_transfer',
      allow_similar: false,
      request_id: expect.stringMatching(/^[0-9a-f-]{36}$/),
      allocations: [
        { invoice_id: FIRST, amount: '1100.00' },
        { invoice_id: SECOND, amount: '300.00' },
      ],
    })
  })

  it('asks before recording what looks like the same payment, with the same id', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/payments/new?customer=${CUSTOMER_ID}`, {
      ...start,
      ...shown,
      [`POST ${base}/payments`]: ({ body }) =>
        (body as { allow_similar: boolean }).allow_similar
          ? { status: 201, body: PAYMENT }
          : apiError(409, 'RC-3 looks like the same payment.', 'similar_payment'),
    })
    await user.type(await screen.findByLabelText('Amount received'), '50')
    await screen.findByLabelText('Amount for ST-1')
    await user.click(screen.getByRole('button', { name: 'Record payment' }))
    expect(await screen.findByText(/RC-3 looks like/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'It is another payment, record it' }))
    expect(await screen.findByRole('heading', { name: 'RC-4' })).toBeInTheDocument()
    const ids = calls
      .filter(({ route }) => route === `POST ${base}/payments`)
      .map(({ body }) => (body as { request_id: string }).request_id)
    expect(ids).toHaveLength(2)
    expect(ids[0]).toBe(ids[1])
  })
})

describe('a payment', () => {
  it('can move to another invoice or cash memo', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/payments/${ID}`, {
      ...shown,
      [OPEN]: ok([invoice(SECOND, 'ST-2', '600.00')]),
      [`PUT ${one}/allocations`]: ok({ ...PAYMENT, version: 3 }),
    })
    await user.click(await screen.findByRole('button', { name: 'Change what it pays' }))
    const first = await screen.findByLabelText('Amount for ST-1')
    expect(first).toHaveValue('1100.00')
    await user.clear(first)
    await user.type(screen.getByLabelText('Amount for ST-2'), '600')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() =>
      expect(calls.find(({ route }) => route === `PUT ${one}/allocations`)?.body).toEqual({
        version: 2,
        allocations: [{ invoice_id: SECOND, amount: '600.00' }],
      }),
    )
  })

  it('is voided with a reason', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/payments/${ID}`, {
      ...shown,
      [`POST ${one}/void`]: ok({ ...PAYMENT, is_void: true }),
    })
    await user.click(await screen.findByRole('button', { name: 'Void payment' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByRole('button', { name: 'Void payment' })).toBeDisabled()
    await user.type(within(dialog).getByLabelText('Reason'), 'Typed twice')
    await user.click(within(dialog).getByRole('button', { name: 'Void payment' }))
    await waitFor(() =>
      expect(calls.find(({ route }) => route === `POST ${one}/void`)?.body).toEqual({
        version: 2,
        reason: 'Typed twice',
      }),
    )
  })

  it('offers no changes to someone who may only look', async () => {
    renderApp(`/payments/${ID}`, {
      ...shown,
      'GET /companies': ok([{ ...EVERFINE, permissions: ['payments.view'] }]),
    })
    expect(await screen.findByRole('heading', { name: 'RC-4' })).toBeInTheDocument()
    for (const name of ['Change what it pays', 'Void payment', 'Email to customer']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    }
  })
})

it('lists payments by method, and the newest on the dashboard', async () => {
  const list = renderApp('/payments?kind=cheque', {
    [`GET ${base}/payments?method=cheque&page=1`]: ok({ items: [PAYMENT], total: 1 }),
  })
  expect(await screen.findByRole('link', { name: 'RC-4' })).toBeInTheDocument()
  list.unmount()

  const recent = { ...PAYMENT, company_id: EVERFINE.id, company_name: EVERFINE.name }
  renderApp('/', {
    [`GET /dashboard?company_id=${EVERFINE.id}`]: ok({
      ...EMPTY_DASHBOARD,
      recent_payments: [recent],
    }),
  })
  expect(await screen.findByText('1,500.00')).toBeInTheDocument()
})
