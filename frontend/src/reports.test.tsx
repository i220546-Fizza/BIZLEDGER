import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { EVERFINE, HASHIR, renderApp } from '@/test/render-app'

const CUSTOMER_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0d01'
const base = `/companies/${EVERFINE.id}`
const ok = (body: unknown) => ({ status: 200, body })

const report = (fields: object = {}) => ({
  title: 'Monthly sales',
  subject: EVERFINE.name,
  columns: [
    { label: 'Month', kind: 'month' },
    { label: 'Cash memos', kind: 'count' },
    { label: 'Sales', kind: 'money' },
  ],
  rows: [{ cells: ['2026-02-01', 2, '12345.60'], record: null }],
  totals: ['Total', 2, '12345.60'],
  note: 'Without cancelled cash memos.',
  ...fields,
})

beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

describe('reports', () => {
  it('formats each kind of value and filters by date', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/reports?date_from=2026-02-01', {
      [`GET ${base}/reports/monthly-sales?date_from=2026-02-01`]: ok(report()),
      [`GET ${base}/reports/monthly-sales?`]: ok(report({ rows: [], totals: null })),
    })
    expect(await screen.findByRole('cell', { name: 'Feb 2026' })).toBeInTheDocument()
    expect(screen.getAllByRole('cell', { name: '12,345.60' })).toHaveLength(2)
    expect(screen.getByRole('cell', { name: 'Total' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'All dates' }))
    expect(await screen.findByText('Nothing to report for these dates')).toBeInTheDocument()
    expect(calls.at(-1)?.route).toBe(`GET ${base}/reports/monthly-sales?`)
  })

  it('links rows to their records and downloads with the same dates', async () => {
    const user = userEvent.setup()
    URL.createObjectURL = vi.fn(() => 'blob:x')
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    const path = `${base}/reports/receivables?date_to=2026-03-01`
    const { calls } = renderApp('/reports?report=receivables&date_to=2026-03-01', {
      [`GET ${path}`]: ok(
        report({
          columns: [
            { label: 'Customer', kind: 'text' },
            { label: 'Total owed', kind: 'money' },
          ],
          rows: [
            { cells: ['Test Buyer', '5.00'], record: { type: 'customer', id: CUSTOMER_ID } },
          ],
          totals: null,
        }),
      ),
      [`GET ${path}&format=csv`]: ok({}),
    })
    const link = await screen.findByRole('link', { name: 'Test Buyer' })
    expect(link).toHaveAttribute('href', `/customers/${CUSTOMER_ID}`)
    await user.click(screen.getByRole('button', { name: 'CSV' }))
    await waitFor(() => expect(click).toHaveBeenCalled())
    expect(calls.at(-1)?.route).toBe(`GET ${path}&format=csv`)
  })

  it('compares companies when none is chosen', async () => {
    localStorage.clear()
    renderApp('/reports', { 'GET /reports/company-sales?': ok(report({ title: 'By company' })) })
    expect(await screen.findByRole('heading', { name: /By company/ })).toBeInTheDocument()
    expect(screen.queryByLabelText('Report')).not.toBeInTheDocument()
  })

  it('is closed to a role without reports', async () => {
    localStorage.setItem('bizledger.company', HASHIR.id)
    renderApp('/reports')
    expect(await screen.findByText('Your role does not include reports.')).toBeInTheDocument()
  })
})

it('shows a customer ledger', async () => {
  renderApp(`/customers/${CUSTOMER_ID}/ledger`, {
    [`GET ${base}/customers/${CUSTOMER_ID}/ledger?`]: ok(report({ title: 'Customer ledger' })),
  })
  expect(await screen.findByRole('cell', { name: 'Feb 2026' })).toBeInTheDocument()
})
