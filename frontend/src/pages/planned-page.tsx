import { Link } from 'react-router'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'

/** Says plainly that a module is not built yet. Replaced as each milestone lands. */
export function PlannedPage({
  title,
  milestone,
  scope,
}: {
  title: string
  milestone: number
  scope: string
}) {
  return (
    <>
      <PageHeader title={title} />
      <div className="max-w-2xl rounded-lg border bg-muted px-5 py-6">
        <h2 className="font-semibold">Not built yet. Planned for Milestone {milestone}.</h2>
        <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">{scope}</p>
        <Button asChild variant="outline" size="sm" className="mt-5">
          <Link to="/">Back to dashboard</Link>
        </Button>
      </div>
    </>
  )
}
