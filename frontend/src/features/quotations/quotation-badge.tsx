import { Badge } from '@/components/ui/badge'
import { STATUSES, type QuotationStatus } from './use-quotations'

const TONES: Partial<Record<QuotationStatus, 'good' | 'attention'>> = {
  accepted: 'good',
  converted: 'good',
  rejected: 'attention',
  expired: 'attention',
}

export function QuotationBadge({ status }: { status: QuotationStatus }) {
  return <Badge tone={TONES[status]}>{STATUSES[status]}</Badge>
}
