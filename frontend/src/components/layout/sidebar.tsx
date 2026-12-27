import { NavLink } from 'react-router'
import { useHealth } from '@/features/system/use-health'
import { cn } from '@/lib/utils'
import { navigation } from './navigation'

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex h-16 shrink-0 items-center gap-2.5 px-5">
        <img src="/favicon.svg" alt="" className="size-7 rounded-md ring-1 ring-sidebar-border" />
        <span className="text-lg font-semibold tracking-tight text-white">BizLedger</span>
      </div>
      <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 py-2">
        {navigation.map((group, index) => (
          <div key={group.heading ?? index} className="mb-4">
            {group.heading && (
              <h2 className="mb-1 px-2.5 text-xs text-sidebar-muted">{group.heading}</h2>
            )}
            <ul className="space-y-0.5">
              {group.items.map(({ label, path, icon: Icon }) => (
                <li key={path}>
                  <NavLink
                    to={path}
                    end={path === '/'}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center gap-3 rounded-md px-2.5 py-2 text-sm outline-none hover:bg-sidebar-accent/60 focus-visible:ring-2 focus-visible:ring-sidebar-muted',
                        isActive &&
                          'bg-sidebar-accent font-medium text-sidebar-accent-foreground hover:bg-sidebar-accent',
                      )
                    }
                  >
                    <Icon className="size-4 shrink-0 text-sidebar-muted" aria-hidden />
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <SystemState />
    </div>
  )
}

function SystemState() {
  const { data, isPending } = useHealth()
  const healthy = data?.status === 'ok'
  const text = isPending ? 'Checking system' : healthy ? 'System connected' : 'System needs attention'
  return (
    <p className="flex items-center gap-2 border-t border-sidebar-border px-5 py-3.5 text-xs">
      <span
        aria-hidden
        className={cn(
          'size-2 rounded-full',
          isPending ? 'bg-sidebar-muted' : healthy ? 'bg-[#6fc3b3]' : 'bg-[#e39a7b]',
        )}
      />
      {text}
    </p>
  )
}
