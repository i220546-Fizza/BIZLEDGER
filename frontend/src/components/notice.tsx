import { CircleAlertIcon, InfoIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export function Notice({
  tone = 'info',
  children,
}: {
  tone?: 'info' | 'problem'
  children: ReactNode
}) {
  const Icon = tone === 'problem' ? CircleAlertIcon : InfoIcon
  return (
    <div
      role={tone === 'problem' ? 'alert' : undefined}
      className={cn(
        'mb-6 flex items-start gap-2.5 rounded-md border px-4 py-3 text-sm',
        tone === 'problem'
          ? 'border-terracotta/30 bg-terracotta-soft text-terracotta'
          : 'bg-secondary text-secondary-foreground',
      )}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  )
}
