import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'
import { App } from '@/App'
import { CompanyProvider } from '@/features/companies/company-provider'

export const EVERFINE = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0a01',
  name: 'Everfine Printers',
  slug: 'everfine-printers',
  missing_details: ['Logo', 'NTN'],
}
export const HASHIR = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0a02',
  name: 'Hashir Associates',
  slug: 'hashir-associates',
  missing_details: [],
}
export const HEALTHY = {
  status: 'ok',
  version: '0.1.0',
  environment: 'development',
  database: 'connected',
  migrations: 'current',
}

type Reply = { status: number; body: unknown }

/** Render the whole app against a stand-in for the API. */
export function renderApp(path: string, replies: Record<string, Reply> = {}) {
  const routes: Record<string, Reply> = {
    '/api/v1/health': { status: 200, body: HEALTHY },
    '/api/v1/companies': { status: 200, body: [EVERFINE, HASHIR] },
    ...replies,
  }
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const reply = routes[String(input)]
    if (!reply) throw new TypeError('Failed to fetch')
    return Response.json(reply.body, { status: reply.status })
  })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <CompanyProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </CompanyProvider>
    </QueryClientProvider>,
  )
}
