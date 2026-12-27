import type { ReactNode } from 'react'

/** The frame around sign-in and password screens. */
export function AuthLayout({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <div className="flex min-h-dvh flex-col bg-muted">
      <header className="flex h-16 shrink-0 items-center gap-2.5 bg-sidebar px-5 sm:px-8">
        <img src="/favicon.svg" alt="" className="size-7 rounded-md ring-1 ring-sidebar-border" />
        <span className="text-lg font-semibold tracking-tight text-white">BizLedger</span>
      </header>
      <main className="flex flex-1 items-start justify-center px-4 py-10 sm:pt-[12vh]">
        <div className="w-full max-w-md rounded-lg border bg-card p-6 shadow-sm sm:p-8">
          <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
          {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
          <div className="mt-6">{children}</div>
        </div>
      </main>
    </div>
  )
}
