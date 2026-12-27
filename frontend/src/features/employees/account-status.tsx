import { Badge } from '@/components/ui/badge'
import type { Account } from './use-employees'

export function AccountStatus({
  status,
  hasAccess = true,
}: {
  status: Account['status']
  hasAccess?: boolean
}) {
  if (status === 'deactivated') return <Badge tone="attention">Account deactivated</Badge>
  if (!hasAccess) return <Badge tone="attention">Access deactivated</Badge>
  if (status === 'invited') return <Badge>Has not set a password</Badge>
  return <Badge tone="good">Active</Badge>
}
