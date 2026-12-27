import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

const TONES = {
  good: 'bg-teal-soft text-primary',
  neutral: 'bg-secondary text-secondary-foreground',
  attention: 'bg-terracotta-soft text-terracotta',
}

export function Badge({
  tone = 'neutral',
  children,
}: {
  tone?: keyof typeof TONES
  children: ReactNode
}) {
  return (
    <span
      className={cn(
        'inline-flex rounded-sm px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        TONES[tone],
      )}
    >
      {children}
    </span>
  )
}
