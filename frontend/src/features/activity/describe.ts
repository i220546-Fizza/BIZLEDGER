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
}

const change = z.object({ from: z.string().nullable(), to: z.string().nullable() })

export function describeAction(action: string): string {
  return ACTIONS[action] ?? action
}

/** One line for each detail, such as "Phone: blank → 051-000". */
export function describeDetails(details: Record<string, unknown>): string[] {
  return Object.entries(details).map(([field, value]) => {
    const label = FIELDS[field] ?? field
    const parsed = change.safeParse(value)
    if (parsed.success) {
      return `${label}: ${parsed.data.from ?? 'blank'} → ${parsed.data.to ?? 'blank'}`
    }
    return `${label}: ${String(value)}`
  })
}
