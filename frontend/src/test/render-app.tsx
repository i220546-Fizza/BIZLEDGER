import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'
import { App } from '@/App'
import { AuthProvider } from '@/features/auth/auth-provider'

const ADMIN_PERMISSIONS = [
  'audit.view',
  'company.edit',
  'company.view',
  'customers.manage',
  'customers.view',
  'employees.manage',
  'employees.view',
  'products.manage',
  'products.view',
  'invoices.view',
  'invoices.create',
  'invoices.approve',
  'quotations.view',
  'quotations.manage',
  'payments.view',
  'payments.manage',
  'emails.send',
  'reports.view',
  'settings.manage',
]
export const EVERFINE = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0a01',
  name: 'Everfine Printers',
  slug: 'everfine-printers',
  is_active: true,
  role: 'Company Admin',
  permissions: ADMIN_PERMISSIONS,
  missing_details: ['Logo', 'NTN'],
}
export const HASHIR = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0a02',
  name: 'Hashir Associates',
  slug: 'hashir-associates',
  is_active: true,
  role: 'Viewer',
  permissions: ['company.view', 'customers.view', 'products.view', 'invoices.view', 'quotations.view'],
  missing_details: [],
}
export const EVERFINE_DETAILS = {
  id: EVERFINE.id,
  is_active: true,
  name: EVERFINE.name,
  address: null,
  phone: '111',
  email: null,
  ntn: null,
  strn: null,
  cnic: null,
  bank_details: null,
  logo_version: null,
  permissions: ADMIN_PERMISSIONS,
}
export const HEALTHY = {
  status: 'ok',
  version: '0.2.0',
  environment: 'development',
  database: 'connected',
  migrations: 'current',
}
export const USER = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0b01',
  email: 'admin@example.com',
  full_name: 'Test Admin',
  is_super_admin: false,
  has_recovery_code: true,
}
export const SIGNED_IN = { status: 200, body: { access_token: 'first', user: USER } }

/** What a company without any invoices reports. */
export const EMPTY_DASHBOARD = {
  total_sales: '0.00',
  outstanding: '0.00',
  invoices: 0,
  paid: 0,
  partially_paid: 0,
  unpaid: 0,
  credited: 0,
  overdue: 0,
  quotations: { issued: 0, open: 0, accepted: 0, rejected: 0, expired: 0 },
  months: [{ month: '2026-01-01', amount: '0.00' }],
  top_customers: [],
  recent_invoices: [],
  recent_payments: [],
}

type Reply = { status: number; body?: unknown }
type Handler = Reply | ((request: { body: unknown; token: string | null }) => Reply)

export function apiError(status: number, message: string, code = 'x'): Reply {
  return { status, body: { error: { code, message } } }
}

/**
 * Render the whole app, signed in, against a stand-in for the API.
 * Keys look like "GET /companies".
 */
export function renderApp(path: string, replies: Record<string, Handler> = {}) {
  const routes: Record<string, Handler> = {
    'POST /auth/refresh': SIGNED_IN,
    'GET /health': { status: 200, body: HEALTHY },
    'GET /companies': { status: 200, body: [EVERFINE, HASHIR] },
    'GET /dashboard': { status: 200, body: EMPTY_DASHBOARD },
    [`GET /dashboard?company_id=${EVERFINE.id}`]: { status: 200, body: EMPTY_DASHBOARD },
    [`GET /dashboard?company_id=${HASHIR.id}`]: { status: 200, body: EMPTY_DASHBOARD },
    ...replies,
  }
  const calls: { route: string; body: unknown }[] = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const route = `${init?.method ?? 'GET'} ${String(input).replace('/api/v1', '')}`
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : init?.body
    calls.push({ route, body })
    const handler = routes[route]
    if (!handler) throw new TypeError(`No reply for ${route}`)
    const token = new Headers(init?.headers).get('Authorization')
    const reply = typeof handler === 'function' ? handler({ body, token }) : handler
    return reply.body === undefined
      ? new Response(null, { status: reply.status })
      : Response.json(reply.body, { status: reply.status })
  })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  )
  return { ...view, calls }
}
