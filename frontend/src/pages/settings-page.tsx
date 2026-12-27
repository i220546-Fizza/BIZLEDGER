import { CircleAlertIcon, CircleCheckIcon } from 'lucide-react'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { useHealth } from '@/features/system/use-health'

const MIGRATION_TEXT = {
  current: 'Up to date',
  pending: 'Migrations need to be applied',
  unknown: 'Unknown while the database is disconnected',
}

export function SettingsPage() {
  const { data, isPending, isFetching, refetch } = useHealth()

  const rows = data
    ? [
        { label: 'API', ok: true, text: `Running, version ${data.version} (${data.environment})` },
        {
          label: 'Database',
          ok: data.database === 'connected',
          text: data.database === 'connected' ? 'Connected' : 'Not connected',
        },
        {
          label: 'Database structure',
          ok: data.migrations === 'current',
          text: MIGRATION_TEXT[data.migrations],
        },
      ]
    : [{ label: 'API', ok: false, text: 'Not reachable. Check that the backend is running.' }]

  return (
    <>
      <PageHeader
        title="Settings"
        description="Company, tax and email settings are added with the modules that use them."
      />
      <section aria-labelledby="system-status" className="max-w-2xl rounded-lg border">
        <div className="flex items-center justify-between gap-4 border-b px-4 py-2.5">
          <h2 id="system-status" className="text-sm font-semibold">
            System status
          </h2>
          <Button variant="outline" size="sm" onClick={() => refetch()} disabled={isFetching}>
            Check again
          </Button>
        </div>
        {isPending ? (
          <p className="px-4 py-6 text-sm text-muted-foreground">Checking the system</p>
        ) : (
          <dl className="divide-y text-sm">
            {rows.map(({ label, ok, text }) => (
              <div key={label} className="grid gap-1 px-4 py-3 sm:grid-cols-[11rem_1fr]">
                <dt className="text-muted-foreground">{label}</dt>
                <dd className="flex items-center gap-2">
                  {ok ? (
                    <CircleCheckIcon className="size-4 shrink-0 text-primary" aria-hidden />
                  ) : (
                    <CircleAlertIcon className="size-4 shrink-0 text-terracotta" aria-hidden />
                  )}
                  {text}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </section>
    </>
  )
}
