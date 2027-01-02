import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiError, EVERFINE, renderApp, SIGNED_IN } from '@/test/render-app'

const SIGNED_OUT = {
  'POST /auth/refresh': apiError(401, 'Your session has ended.'),
  'GET /auth/options': {
    status: 200,
    body: { registration_open: true, first_account: false, email_reset: false },
  },
}
const CODE = 'ABCDE-FGHJK-LMNPQ-RSTUV'
const REGISTERED = { status: 201, body: { ...SIGNED_IN.body, recovery_code: CODE } }
const NEW_INSTALLATION = {
  ...SIGNED_OUT,
  'GET /auth/options': {
    status: 200,
    body: { registration_open: true, first_account: true, email_reset: false },
  },
}

describe('sign-in', () => {
  it('asks for sign-in, then opens the page that was requested', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/companies', { ...SIGNED_OUT, 'POST /auth/login': SIGNED_IN })

    await user.type(await screen.findByLabelText('Email'), 'admin@example.com')
    await user.type(screen.getByLabelText('Password'), 'a password')
    expect(calls.map((call) => call.route)).not.toContain('GET /companies')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Companies' })).toBeInTheDocument()
    expect(calls).toContainEqual({
      route: 'POST /auth/login',
      body: { email: 'admin@example.com', password: 'a password' },
    })
    // Neither token may end up where a script could read it later.
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain('first')
  })

  it('shows why sign-in failed', async () => {
    const user = userEvent.setup()
    renderApp('/login', {
      ...SIGNED_OUT,
      'POST /auth/login': apiError(401, 'The email or password is not correct.'),
    })
    await user.type(await screen.findByLabelText('Email'), 'admin@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('not correct')
  })

  it('shows and hides the typed password without submitting', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/login', SIGNED_OUT)
    const password = await screen.findByLabelText('Password')
    await user.type(password, 'a password')
    expect(password).toHaveAttribute('type', 'password')

    await user.click(screen.getByRole('button', { name: 'Show password' }))
    expect(password).toHaveAttribute('type', 'text')
    expect(password).toHaveValue('a password')

    await user.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(password).toHaveAttribute('type', 'password')
    expect(calls.map((call) => call.route)).not.toContain('POST /auth/login')
  })

  it('does not treat a server failure as a sign-out', async () => {
    renderApp('/', { 'POST /auth/refresh': { status: 502, body: null } })
    expect(await screen.findByText('BizLedger is not reachable')).toBeInTheDocument()
    expect(screen.queryByLabelText('Password')).not.toBeInTheDocument()
  })

  it('renews an expired access token once and repeats the request', async () => {
    let refreshes = 0
    const { calls } = renderApp('/companies', {
      'POST /auth/refresh': () => {
        refreshes += 1
        const access_token = refreshes === 1 ? 'expired' : 'fresh'
        return { status: 200, body: { ...SIGNED_IN.body, access_token } }
      },
      'GET /companies': ({ token }) =>
        token === 'Bearer fresh'
          ? { status: 200, body: [EVERFINE] }
          : apiError(401, 'Sign in to continue.'),
    })
    expect(await screen.findByRole('link', { name: 'Everfine Printers' })).toBeInTheDocument()
    expect(refreshes).toBe(2)
    expect(calls.filter((call) => call.route === 'GET /companies')).toHaveLength(2)
  })

  it('signs out', async () => {
    const user = userEvent.setup()
    renderApp('/', { 'POST /auth/logout': { status: 204 } })
    await user.click(await screen.findByRole('button', { name: 'User menu' }))
    await user.click(screen.getByRole('menuitem', { name: 'Sign out' }))
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('says so when signing out did not work', async () => {
    const user = userEvent.setup()
    renderApp('/', { 'POST /auth/logout': apiError(503, 'The database is not reachable.') })
    await user.click(await screen.findByRole('button', { name: 'User menu' }))
    await user.click(screen.getByRole('menuitem', { name: 'Sign out' }))
    expect(await screen.findByText('You are still signed in')).toBeInTheDocument()
  })
})

describe('setting a password', () => {
  it('uses the token from the link', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/set-password#token=abc', {
      ...SIGNED_OUT,
      'POST /auth/set-password': { status: 204 },
    })
    await user.type(await screen.findByLabelText('New password'), 'long enough password')
    await user.type(screen.getByLabelText('Repeat the password'), 'something else')
    await user.click(screen.getByRole('button', { name: 'Save password' }))
    expect(await screen.findByText('The passwords do not match.')).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Repeat the password'))
    await user.type(screen.getByLabelText('Repeat the password'), 'long enough password')
    await user.click(screen.getByRole('button', { name: 'Save password' }))

    expect(await screen.findByText(/Your password is set/)).toBeInTheDocument()
    await waitFor(() =>
      expect(calls).toContainEqual({
        route: 'POST /auth/set-password',
        body: { token: 'abc', password: 'long enough password' },
      }),
    )
  })

  it('explains an incomplete link', async () => {
    renderApp('/set-password', SIGNED_OUT)
    expect(await screen.findByText('This link is not complete')).toBeInTheDocument()
  })
})

describe('registration', () => {
  it('creates the owner account from the sign-in page and opens the app', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/login', { ...NEW_INSTALLATION, 'POST /auth/register': REGISTERED })
    await user.click(await screen.findByRole('link', { name: "Register the owner's account" }))

    await user.type(await screen.findByLabelText('Full name'), 'Test Admin')
    await user.type(screen.getByLabelText('Email'), 'admin@example.com')
    await user.type(screen.getByLabelText('Password'), 'long enough password')
    await user.type(screen.getByLabelText('Repeat the password'), 'something else')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('The passwords do not match.')).toBeInTheDocument()
    expect(calls.map((call) => call.route)).not.toContain('POST /auth/register')

    await user.clear(screen.getByLabelText('Repeat the password'))
    await user.type(screen.getByLabelText('Repeat the password'), 'long enough password')
    await user.click(screen.getByRole('button', { name: 'Create account' }))

    // The code is shown before the app opens, because it cannot be shown again.
    expect(await screen.findByLabelText('Recovery code')).toHaveValue(CODE)
    expect(screen.queryByRole('button', { name: 'User menu' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /I saved the code/ }))
    expect(await screen.findByRole('button', { name: 'User menu' })).toBeInTheDocument()
    expect(calls).toContainEqual({
      route: 'POST /auth/register',
      body: {
        full_name: 'Test Admin',
        email: 'admin@example.com',
        password: 'long enough password',
      },
    })
  })

  it('tells later people that they need access first', async () => {
    const user = userEvent.setup()
    renderApp('/login', SIGNED_OUT)
    await user.click(await screen.findByRole('link', { name: 'Register' }))
    expect(await screen.findByText(/after an administrator gives you access/)).toBeInTheDocument()
  })

  it('explains an account without a company', async () => {
    renderApp('/', { 'GET /companies': { status: 200, body: [] } })
    expect(await screen.findByText(/do not have access to a company yet/)).toBeInTheDocument()
  })
})

describe('a forgotten password', () => {
  it('is reset with the recovery code, and the next code is shown', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/login', {
      ...SIGNED_OUT,
      'POST /auth/reset-with-code': { status: 200, body: { recovery_code: CODE } },
    })
    await user.click(await screen.findByRole('link', { name: 'Forgot your password?' }))
    await user.type(await screen.findByLabelText('Email'), 'admin@example.com')
    await user.type(screen.getByLabelText('Recovery code'), 'old code')
    await user.type(screen.getByLabelText('New password'), 'long enough password')
    await user.type(screen.getByLabelText('Repeat the password'), 'long enough password')
    await user.click(screen.getByRole('button', { name: 'Change password' }))

    expect(await screen.findByText('Your password is changed')).toBeInTheDocument()
    expect(screen.getByLabelText('Recovery code')).toHaveValue(CODE)
    expect(calls).toContainEqual({
      route: 'POST /auth/reset-with-code',
      body: {
        email: 'admin@example.com',
        recovery_code: 'old code',
        password: 'long enough password',
      },
    })
    expect(screen.queryByRole('button', { name: /Email me/ })).not.toBeInTheDocument()
  })

  it('can use email when the server has it', async () => {
    const user = userEvent.setup()
    renderApp('/forgot-password', {
      ...SIGNED_OUT,
      'GET /auth/options': {
        status: 200,
        body: { registration_open: true, first_account: false, email_reset: true },
      },
      'POST /auth/forgot-password': { status: 202, body: {} },
    })
    await user.click(await screen.findByText('I do not have a code'))
    await user.click(await screen.findByRole('button', { name: 'Email me a link instead' }))
    await user.type(screen.getByLabelText('Email'), 'admin@example.com')
    await user.click(screen.getByRole('button', { name: 'Send link' }))
    expect(await screen.findByText(/a link is on its way/)).toBeInTheDocument()
  })

  it('is prepared for from the dashboard, for an account without a code', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/', {
      'POST /auth/refresh': {
        status: 200,
        body: { ...SIGNED_IN.body, user: { ...SIGNED_IN.body.user, has_recovery_code: false } },
      },
      'POST /auth/recovery-code': { status: 201, body: { recovery_code: CODE } },
    })
    await user.click(await screen.findByRole('link', { name: 'Create one now' }))
    await user.type(await screen.findByLabelText('Your password'), 'a password')
    await user.click(screen.getByRole('button', { name: 'Create recovery code' }))
    expect(await screen.findByLabelText('Recovery code')).toHaveValue(CODE)
    expect(calls).toContainEqual({
      route: 'POST /auth/recovery-code',
      body: { current_password: 'a password' },
    })
  })
})
