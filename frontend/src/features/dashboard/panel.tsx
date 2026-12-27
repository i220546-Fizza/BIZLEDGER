import { useId, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export function Panel({
  title,
  className,
  children,
}: {
  title: string
  className?: string
  children: ReactNode
}) {
  const id = useId()
  return (
    <section
      aria-labelledby={id}
      className={cn('flex flex-col overflow-hidden rounded-lg border bg-card', className)}
    >
      <h2 id={id} className="border-b px-4 py-3 text-sm font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <p className="flex flex-1 items-center justify-center px-6 py-10 text-center text-sm text-muted-foreground">
      {children}
    </p>
  )
}
