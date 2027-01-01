import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import {
  apiError,
  EVERFINE,
  EVERFINE_DETAILS,
  HASHIR,
  renderApp,
  SIGNED_IN,
  USER,
} from '@/test/render-app'

const SARA = {
  id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0c01',
  user_id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0b02',
  full_name: 'Sara',
  email: 'sara@example.com',
  role_code: 'viewer',
  role_name: 'Viewer',
  is_active: true,
  account_status: 'active',
}
const ROLES = [
  { code: 'manager', name: 'Manager', description: 'Oversees' },
  { code: 'viewer', name: 'Viewer', description: 'Looks' },
]
const company = `/companies/${EVERFINE.id}`

describe('company details', () => {
  it('sends only the fields that changed', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(company, {
      [`GET ${company}`]: { status: 200, body: EVERFINE_DETAILS },
      [`PATCH ${company}`]: { status: 200, body: { ...EVERFINE_DETAILS, ntn: '123' } },
    })
    await user.type(await screen.findByLabelText('NTN'), '123')
    await user.click(screen.getByRole('button', { name: 'Save details' }))

    expect(await screen.findByText('Details saved.')).toBeInTheDocument()
    expect(calls).toContainEqual({ route: `PATCH ${company}`, body: { ntn: '123' } })
  })

  it('is read-only without the edit permission', async () => {
    renderApp(company, {
      [`GET ${company}`]: {
        status: 200,
        body: { ...EVERFINE_DETAILS, permissions: ['company.view'] },
      },
    })
    expect(await screen.findByLabelText('NTN')).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Save details' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Upload logo' })).not.toBeInTheDocument()
  })

  it('offers adding a company only to super admins', async () => {
    const view = renderApp('/companies')
    await screen.findByRole('link', { name: 'Everfine Printers' })
    expect(screen.queryByRole('button', { name: 'Add company' })).not.toBeInTheDocument()
    view.unmount()

    renderApp('/companies', {
      'POST /auth/refresh': {
        status: 200,
        body: { ...SIGNED_IN.body, user: { ...USER, is_super_admin: true } },
      },
    })
    expect(await screen.findByRole('button', { name: 'Add company' })).toBeInTheDocument()
  })
})

describe('employees', () => {
  const people = {
    'GET /roles': { status: 200, body: ROLES },
    [`GET ${company}/employees`]: { status: 200, body: [SARA] },
  }

  beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

  it('adds an employee and shows the link once', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/employees', {
      ...people,
      [`POST ${company}/employees`]: {
        status: 201,
        body: {
          employee: { ...SARA, full_name: 'Omar', account_status: 'invited' },
          password_link: { emailed: false, link: 'http://x/set-password#token=abc' },
        },
      },
    })
    await user.click(await screen.findByRole('button', { name: 'Add employee' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Full name'), 'Omar')
    await user.type(within(dialog).getByLabelText('Email'), 'omar@example.com')
    await within(dialog).findByRole('option', { name: 'Viewer' })
    await user.selectOptions(within(dialog).getByLabelText('Role'), 'viewer')
    await user.click(within(dialog).getByRole('button', { name: 'Add employee' }))

    expect(await screen.findByLabelText('Password link')).toHaveValue(
      'http://x/set-password#token=abc',
    )
    expect(calls).toContainEqual({
      route: `POST ${company}/employees`,
      body: { full_name: 'Omar', email: 'omar@example.com', role_code: 'viewer' },
    })
  })

  it('asks who registered before giving an existing account access', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/employees', {
      ...people,
      [`POST ${company}/employees`]: ({ body }) =>
        (body as { registered_account?: string }).registered_account
          ? { status: 201, body: { employee: SARA, password_link: null } }
          : apiError(409, 'Sara registered an account.', 'registered_account'),
    })
    await user.click(await screen.findByRole('button', { name: 'Add employee' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Full name'), 'Sara')
    await user.type(within(dialog).getByLabelText('Email'), 'sara@example.com')
    await within(dialog).findByRole('option', { name: 'Viewer' })
    await user.selectOptions(within(dialog).getByLabelText('Role'), 'viewer')
    await user.click(within(dialog).getByRole('button', { name: 'Add employee' }))
    await user.click(await screen.findByRole('button', { name: 'It was them, give access' }))

    expect(await screen.findByText(/already has a BizLedger account/)).toBeInTheDocument()
    expect(calls).toContainEqual({
      route: `POST ${company}/employees`,
      body: {
        full_name: 'Sara',
        email: 'sara@example.com',
        role_code: 'viewer',
        registered_account: 'keep',
      },
    })
  })

  it('changes a role, and shows a refusal from the server', async () => {
    const user = userEvent.setup()
    let refuse = true
    renderApp('/employees', {
      ...people,
      [`PATCH ${company}/employees/${SARA.id}`]: () =>
        refuse
          ? apiError(403, 'Your role does not allow this.')
          : { status: 200, body: { ...SARA, role_code: 'manager', role_name: 'Manager' } },
    })
    await user.click(await screen.findByRole('button', { name: 'Manage Sara' }))
    await screen.findByRole('option', { name: 'Manager' })
    await user.selectOptions(screen.getByLabelText('Role'), 'manager')
    await user.click(screen.getByRole('button', { name: 'Save role' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('does not allow')

    refuse = false
    await user.click(screen.getByRole('button', { name: 'Save role' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('hides the list from roles without it', async () => {
    localStorage.setItem('bizledger.company', HASHIR.id)
    const { calls } = renderApp('/employees')
    expect(await screen.findByText(/does not include the employee list/)).toBeInTheDocument()
    expect(calls.map((call) => call.route)).not.toContain(`GET /companies/${HASHIR.id}/employees`)
  })

  it('describes activity in plain words', async () => {
    const user = userEvent.setup()
    renderApp('/employees', {
      ...people,
      [`GET ${company}/audit-logs`]: {
        status: 200,
        body: {
          entries: [
            {
              id: SARA.id,
              created_at: '2026-01-02T03:04:05Z',
              action: 'company.updated',
              subject: 'Everfine Printers',
              actor_name: 'Test Admin',
              company_name: 'Everfine Printers',
              details: { phone: { from: null, to: '222' } },
            },
          ],
          next_before: null,
        },
      },
    })
    await user.click(await screen.findByRole('button', { name: 'Activity' }))
    expect(await screen.findByText(/Company details changed/)).toBeInTheDocument()
    expect(screen.getByText('Phone: blank → 222')).toBeInTheDocument()
  })
})
