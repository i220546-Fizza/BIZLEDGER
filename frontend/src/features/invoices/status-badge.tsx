import { Badge } from '@/components/ui/badge'
import { STATUSES, type InvoiceStatus } from './use-invoices'

const TONES: Partial<Record<InvoiceStatus, 'good' | 'attention'>> = {
  approved: 'good',
  sent: 'good',
  paid: 'good',
  partially_paid: 'good',
  pending_approval: 'attention',
  overdue: 'attention',
}

export function StatusBadge({ status }: { status: InvoiceStatus }) {
  return <Badge tone={TONES[status]}>{STATUSES[status]}</Badge>
}
