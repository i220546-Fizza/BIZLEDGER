import { MenuIcon } from 'lucide-react'
import { useState } from 'react'
import { Link, Outlet } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { CompanySwitcher } from '@/features/companies/company-switcher'
import { useHealth } from '@/features/system/use-health'
import { Sidebar } from './sidebar'
import { UserMenu } from './user-menu'

export function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const health = useHealth()
  const hasProblem = !health.isPending && health.data?.status !== 'ok'

  return (
    <div className="min-h-dvh lg:pl-60">
      <aside className="fixed inset-y-0 left-0 hidden w-60 lg:block">
        <Sidebar />
      </aside>

      <div className="sticky top-0 z-40 flex h-16 items-center gap-2 border-b bg-background px-4 sm:px-6 lg:px-8">
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" className="-ml-2 lg:hidden" aria-label="Open menu">
              <MenuIcon className="size-5" />
            </Button>
          </SheetTrigger>
          <SheetContent className="text-white" aria-describedby={undefined}>
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <Sidebar onNavigate={() => setMenuOpen(false)} />
          </SheetContent>
        </Sheet>
        <CompanySwitcher />
        <div className="ml-auto">
          <UserMenu />
        </div>
      </div>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {hasProblem && (
          <Notice tone="problem">
            BizLedger cannot reach its data right now.{' '}
            <Link to="/settings" className="font-medium underline underline-offset-2">
              See system status
            </Link>
          </Notice>
        )}
        <Outlet />
      </main>
    </div>
  )
}
