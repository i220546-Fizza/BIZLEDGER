import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { apiError, EVERFINE, renderApp } from '@/test/render-app'

const PAYMENT_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f3a01'
const EMAIL_ID = '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f4a01'
const base = `/companies/${EVERFINE.id}`
const ok = (body: unknown) => ({ status: 200, body })

const PAYMENT = {
  id: PAYMENT_ID,
  number: 'RC-4',
  customer_id: '7d0f3a52-9d0b-4c53-8a35-5f8b8d1f0d01',
  customer_name: 'Test Buyer',
  paid_on: '2026-01-20',
  method: 'cash',
  reference: null,
  amount: '10.00',
  unapplied: '10.00',
  is_void: false,
  version: 1,
  notes: null,
  void_reason: null,
  allocations: [],
}
const EMAIL = {
  id: EMAIL_ID,
  document_type: 'receipt',
  document_id: PAYMENT_ID,
  document_number: 'RC-4',
  to: ['buyer@example.com'],
  subject: 'Receipt',
  message: 'Thank you',
  status: 'failed',
  attempts: 1,
  last_error: 'The mail server refused the message (code 550).',
  sender_name: 'Test Admin',
  created_at: '2026-01-20T10:00:00Z',
  next_attempt_at: null,
  sent_at: null,
}
const DRAFT = { is_set_up: true, to: 'buyer@example.com', subject: 'Receipt', message: 'Hello' }
const draftRoute = `GET ${base}/emails/draft?document_type=receipt&document_id=${PAYMENT_ID}`
const shown = {
  [`GET ${base}/payments/${PAYMENT_ID}`]: ok(PAYMENT),
  [`GET ${base}/payments/${PAYMENT_ID}/history`]: ok({ entries: [] }),
  [`GET ${base}/emails?document_id=${PAYMENT_ID}&page=1`]: ok({ items: [], total: 0 }),
  [draftRoute]: ok(DRAFT),
}

beforeEach(() => localStorage.setItem('bizledger.company', EVERFINE.id))

describe('emailing a document', () => {
  it('sends to several checked addresses', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp(`/payments/${PAYMENT_ID}`, {
      ...shown,
      [`POST ${base}/emails`]: { status: 202, body: { ...EMAIL, status: 'queued' } },
    })
    await user.click(await screen.findByRole('button', { name: 'Email to customer' }))
    const to = await screen.findByLabelText('To')
    expect(to).toHaveValue('buyer@example.com')
    await user.type(to, ', wrong')
    await user.click(screen.getByRole('button', { name: 'Send email' }))
    expect(await screen.findByText(/Enter a valid email address/)).toBeInTheDocument()
    await user.type(to, '@example.com')
    await user.click(screen.getByRole('button', { name: 'Send email' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(calls.find(({ route }) => route === `POST ${base}/emails`)?.body).toMatchObject({
      document_type: 'receipt',
      document_id: PAYMENT_ID,
      to: ['buyer@example.com', 'wrong@example.com'],
      subject: 'Receipt',
      message: 'Hello',
    })
  })

  it('says so when email is not set up', async () => {
    const user = userEvent.setup()
    renderApp(`/payments/${PAYMENT_ID}`, {
      ...shown,
      [draftRoute]: ok({ ...DRAFT, is_set_up: false }),
    })
    await user.click(await screen.findByRole('button', { name: 'Email to customer' }))
    expect(await screen.findByText(/Email is not set up for this company yet/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Send email' })).not.toBeInTheDocument()
  })
})

it('shows why an email failed and sends it again', async () => {
  const user = userEvent.setup()
  const { calls } = renderApp('/emails', {
    [`GET ${base}/emails?page=1`]: ok({ items: [EMAIL], total: 1 }),
    [`POST ${base}/emails/${EMAIL_ID}/retry`]: { status: 202, body: { ...EMAIL, status: 'queued' } },
  })
  expect(await screen.findByText(/code 550/)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Send again' }))
  await waitFor(() => expect(calls.some(({ route }) => route.endsWith('/retry'))).toBe(true))
})

describe('email settings', () => {
  const settings = {
    host: 'smtp.example.com',
    port: 587,
    security: 'starttls',
    username: 'billing',
    has_password: true,
    from_name: 'Everfine Printers',
    from_address: 'billing@example.com',
  }
  const path = `${base}/settings/email`
  const page = {
    [`GET ${base}/settings/documents`]: apiError(500, 'Not part of this test.'),
    [`GET ${base}/settings/tax-rates`]: ok([]),
    [`GET ${base}/settings/numbering`]: ok([]),
  }
  const section = async () => within(await screen.findByRole('region', { name: 'Email' }))

  it('keeps the saved password when the field stays blank', async () => {
    const user = userEvent.setup()
    const { calls } = renderApp('/settings', {
      ...page,
      [`GET ${path}`]: ok({ can_save_password: true, settings }),
      [`PUT ${path}`]: ok({ can_save_password: true, settings }),
    })
    const form = await section()
    expect(await form.findByLabelText('Password')).toHaveValue('')
    await user.type(form.getByLabelText('Sender name'), ' Ltd')
    expect(form.getByRole('button', { name: 'Send a test to my address' })).toBeDisabled()
    await user.click(form.getByRole('button', { name: 'Save email settings' }))
    await waitFor(() =>
      expect(calls.find(({ route }) => route === `PUT ${path}`)?.body).toMatchObject({
        port: 587,
        password: null,
        from_name: 'Everfine Printers Ltd',
      }),
    )
  })

  it('shows the result of a test, and a missing server key', async () => {
    const user = userEvent.setup()
    renderApp('/settings', {
      ...page,
      [`GET ${path}`]: ok({ can_save_password: false, settings }),
      [`POST ${path}/test`]: ok({
        ok: false,
        sent_to: 'admin@example.com',
        error: 'The mail server could not be reached.',
      }),
    })
    const form = await section()
    expect(await form.findByText(/has no ENCRYPTION_KEY yet/)).toBeInTheDocument()
    await user.click(form.getByRole('button', { name: 'Send a test to my address' }))
    expect(await form.findByText('The mail server could not be reached.')).toBeInTheDocument()
  })
})
