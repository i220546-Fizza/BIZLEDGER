import { z } from 'zod'

const ACTIONS: Record<string, string> = {
  login: 'Signed in',
  'login.failed': 'Failed sign-in',
  logout: 'Signed out',
  'session.token_reused': 'Session ended because an old sign-in was reused',
  'password.set': 'Password set from a link',
  'password.changed': 'Password changed',
  'password.reset_requested': 'Password reset requested',
  'company.created': 'Company added',
  'company.updated': 'Company details changed',
  'company.activated': 'Company activated',
  'company.deactivated': 'Company deactivated',
  'company.logo_changed': 'Logo changed',
  'company.logo_removed': 'Logo removed',
  'employee.added': 'Employee added',
  'employee.role_changed': 'Role changed',
  'employee.activated': 'Access activated',
  'employee.deactivated': 'Access deactivated',
  'employee.password_link_created': 'Password link created',
  'customer.created': 'Customer added',
  'customer.updated': 'Customer changed',
  'product.created': 'Product added',
  'product.updated': 'Product changed',
  'category.created': 'Category added',
  'category.renamed': 'Category renamed',
  'category.deleted': 'Category deleted',
  'invoice.created': 'Invoice or cash memo draft created',
  'invoice.updated': 'Invoice or cash memo draft changed',
  'invoice.deleted': 'Invoice or cash memo draft deleted',
  'invoice.recalculated': 'Totals updated after a tax rate change',
  'invoice.submitted': 'Invoice or cash memo submitted for approval',
  'invoice.sent_back': 'Invoice or cash memo sent back to draft',
  'invoice.approved': 'Invoice or cash memo approved',
  'invoice.sent': 'Invoice or cash memo marked as sent',
  'invoice.cancelled': 'Invoice or cash memo cancelled',
  'invoice.payment_applied': 'Payment applied',
  'invoice.payment_removed': 'Payment taken off',
  'quotation.created': 'Quotation draft created',
  'quotation.updated': 'Quotation draft changed',
  'quotation.deleted': 'Quotation draft deleted',
  'quotation.recalculated': 'Totals updated after a tax rate change',
  'quotation.issued': 'Quotation issued',
  'quotation.accepted': 'Quotation accepted',
  'quotation.rejected': 'Quotation rejected',
  'quotation.reopened': "Customer's answer undone",
  'quotation.converted': 'Quotation converted to an invoice or cash memo',
  'credit_note.issued': 'Credit note issued',
  'payment.recorded': 'Payment recorded',
  'payment.voided': 'Payment voided',
  'email.queued': 'Email queued',
  'email.retried': 'Email queued again',
  'email.sent': 'Email sent',
  'email.failed': 'Email not sent',
  'email_settings.added': 'Email set up',
  'email_settings.updated': 'Email settings changed',
  'email_settings.removed': 'Email settings removed',
  'tax_rate.added': 'Tax rate added',
  'tax_rate.deleted': 'Tax rate deleted',
  'numbering.updated': 'Document numbering changed',
  'settings.updated': 'Document settings changed',
  'account.activated': 'Account activated',
  'account.deactivated': 'Account deactivated',
  'account.super_admin_created': 'Super admin created on the server',
  'password.reset_with_code': 'Password reset with a recovery code',
  'password.reset_failed': 'Password reset failed',
  'account.registered': 'Account registered',
  'account.recovery_code_created': 'Recovery code created',
  'account.super_admin_registered': 'Owner account registered',
  'account.password_link_created': 'Password link created on the server',
}

const FIELDS: Record<string, string> = {
  name: 'Name',
  address: 'Address',
  phone: 'Phone',
  email: 'Email',
  ntn: 'NTN',
  strn: 'STRN',
  cnic: 'CNIC',
  bank_details: 'Bank details',
  role: 'Role',
  business_name: 'Business name',
  contact_person: 'Contact person',
  billing_address: 'Billing address',
  shipping_address: 'Shipping address',
  notes: 'Notes',
  is_active: 'Active',
  kind: 'Type',
  sku: 'SKU',
  description: 'Description',
  category: 'Category',
  unit: 'Unit',
  default_price: 'Default price',
  tax_category: 'Tax category',
  total: 'Total',
  reason: 'Reason',
  credit_note: 'Credit note',
  copied_from: 'Copied from',
  corrects: 'Replaces',
  quotation: 'Quotation',
  accepted_on: 'Accepted on',
  payment: 'Payment',
  amount: 'Amount',
  method: 'Method',
  paid_on: 'Paid on',
  to: 'To',
  host: 'Mail server',
  port: 'Port',
  security: 'Security',
  username: 'Username',
  password: 'Password',
  from_name: 'Sender name',
  from_address: 'Sender address',
  po_number: 'PO number',
  rate: 'Rate',
  effective_from: 'From',
  prefix: 'Prefix',
  next_number: 'Next number',
  accent_color: 'Colour',
  show_side_strip: 'Side strip',
  show_amount_in_words: 'Amount in words',
  invoice_note: 'Invoice and cash memo note',
  prices_include_tax: 'Prices include tax',
  payment_terms: 'Payment terms',
  due_days: 'Days to pay',
  quotation_terms: 'Quotation terms',
  quotation_valid_days: 'Days a quotation is valid',
}

const value = z.union([z.string(), z.boolean(), z.number()]).nullable()
const change = z.object({ from: value, to: value })

function show(item: z.infer<typeof value>): string {
  if (typeof item === 'boolean') return item ? 'yes' : 'no'
  return item === null ? 'blank' : String(item)
}

export function describeAction(action: string): string {
  return ACTIONS[action] ?? action
}

/** One line for each detail, such as "Phone: blank → 051-000". */
export function describeDetails(details: Record<string, unknown>): string[] {
  return Object.entries(details).map(([field, detail]) => {
    const label = FIELDS[field] ?? field
    const parsed = change.safeParse(detail)
    if (parsed.success) {
      return `${label}: ${show(parsed.data.from)} → ${show(parsed.data.to)}`
    }
    return `${label}: ${String(detail)}`
  })
}
