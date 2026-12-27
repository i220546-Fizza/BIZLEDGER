import { CircleAlertIcon, CircleCheckIcon, InfoIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

const ICONS = { info: InfoIcon, problem: CircleAlertIcon, success: CircleCheckIcon }
const TONES = {
  info: 'bg-secondary text-secondary-foreground',
  problem: 'border-terracotta/30 bg-terracotta-soft text-terracotta',
  success: 'border-primary/25 bg-teal-soft text-primary',
}

export function Notice({
  tone = 'info',
  children,
}: {
  tone?: 'info' | 'problem' | 'success'
  children: ReactNode
}) {
  const Icon = ICONS[tone]
  return (
    <div
      role={tone === 'problem' ? 'alert' : tone === 'success' ? 'status' : undefined}
      className={cn(
        'mb-6 flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm',
        TONES[tone],
      )}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  )
}
