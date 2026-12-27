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
  'account.activated': 'Account activated',
  'account.deactivated': 'Account deactivated',
  'account.super_admin_created': 'Super admin created on the server',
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
}

const value = z.union([z.string(), z.boolean()]).nullable()
const change = z.object({ from: value, to: value })

function show(item: z.infer<typeof value>): string {
  if (typeof item === 'boolean') return item ? 'yes' : 'no'
  return item ?? 'blank'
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
