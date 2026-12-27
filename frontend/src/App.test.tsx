import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { EVERFINE, HEALTHY, renderApp } from '@/test/render-app'

describe('dashboard', () => {
  it('shows no numbers while there are no records behind them', async () => {
    renderApp('/')
    const label = await screen.findByText('Total sales')
    const figures = label.closest('dl')!
    expect(figures).toHaveTextContent('Outstanding receivables')
    expect(figures.textContent).not.toMatch(/\d/)
    expect(screen.getByText('No invoices yet')).toBeInTheDocument()
  })
})

describe('company switcher', () => {
  it('lists companies from the API and remembers the choice', async () => {
    const user = userEvent.setup()
    const view = renderApp('/')

    await user.click(await screen.findByRole('button', { name: 'Company: All companies' }))
    await user.click(screen.getByRole('menuitemradio', { name: 'Everfine Printers' }))
    expect(screen.getByRole('button', { name: 'Company: Everfine Printers' })).toBeInTheDocument()

    view.unmount()
    renderApp('/')
    expect(
      await screen.findByRole('button', { name: 'Company: Everfine Printers' }),
    ).toBeInTheDocument()
  })

  it('falls back to all companies when the remembered one is gone', async () => {
    localStorage.setItem('bizledger.company', EVERFINE.id)
    const others = [
      { ...EVERFINE, id: crypto.randomUUID() },
      { ...EVERFINE, id: crypto.randomUUID(), name: 'Other' },
    ]
    renderApp('/', { 'GET /companies': { status: 200, body: others } })
    expect(await screen.findByRole('button', { name: 'Company: All companies' })).toBeEnabled()
  })
})

it('selects the only company of someone who has just one', async () => {
  renderApp('/', { 'GET /companies': { status: 200, body: [EVERFINE] } })
  expect(await screen.findByRole('button', { name: 'Company: Everfine Printers' })).toBeDisabled()
})

describe('companies page', () => {
  it('lists what each company still needs', async () => {
    renderApp('/companies')
    const row = (await screen.findByRole('cell', { name: 'Everfine Printers' })).closest('tr')!
    expect(within(row).getByText('Logo, NTN')).toBeInTheDocument()
  })

  it('shows the API error message', async () => {
    renderApp('/companies', {
      'GET /companies': {
        status: 401,
        body: { error: { code: 'not_authenticated', message: 'Sign in to continue.' } },
      },
    })
    expect(await screen.findByText(/Sign in to continue/)).toBeInTheDocument()
  })

  it('rejects a response that does not match the contract', async () => {
    renderApp('/companies', { 'GET /companies': { status: 200, body: [{ name: 'x' }] } })
    expect(await screen.findByText(/unexpected response/)).toBeInTheDocument()
  })
})

describe('system status', () => {
  it('shows a connected database', async () => {
    renderApp('/settings')
    expect(await screen.findByText('Connected')).toBeInTheDocument()
    expect(screen.getByText('Up to date')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('reads the report inside a 503 when the database is down', async () => {
    renderApp('/settings', {
      'GET /health': {
        status: 503,
        body: {
          ...HEALTHY,
          status: 'unavailable',
          database: 'disconnected',
          migrations: 'unknown',
        },
      },
    })
    expect(await screen.findByText('Not connected')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('cannot reach its data')
  })

  it('says so when the API does not answer', async () => {
    renderApp('/settings', { 'GET /health': { status: 502, body: null } })
    expect(await screen.findByText(/Check that the backend is running/)).toBeInTheDocument()
  })
})

it('says plainly that an unbuilt module is not built', async () => {
  renderApp('/invoices')
  expect(await screen.findByText('Not built yet. Planned for Milestone 4.')).toBeInTheDocument()
})
