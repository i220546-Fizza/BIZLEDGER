import { useInfiniteQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, errorMessage } from '@/lib/api'
import { describeAction, describeDetails } from './describe'

const pageSchema = z.object({
  entries: z.array(
    z.object({
      id: z.uuid(),
      created_at: z.string(),
      action: z.string(),
      subject: z.string(),
      actor_name: z.string().nullable(),
      company_name: z.string().nullable(),
      details: z.record(z.string(), z.unknown()),
    }),
  ),
  next_before: z.uuid().nullable(),
})

const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

/** Activity of one company, or of the whole system when companyId is null. */
export function ActivityList({ companyId }: { companyId: string | null }) {
  const path = companyId ? `/companies/${companyId}/audit-logs` : '/audit-logs'
  const { data, error, isPending, hasNextPage, isFetchingNextPage, fetchNextPage } =
    useInfiniteQuery({
      queryKey: ['activity', companyId],
      initialPageParam: null as string | null,
      queryFn: ({ pageParam, signal }) =>
        api(pageParam ? `${path}?before=${pageParam}` : path, pageSchema, { signal }),
      getNextPageParam: (page) => page.next_before,
    })
  const entries = data?.pages.flatMap((page) => page.entries)

  return (
    <section aria-label="Activity">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-36" role="status" aria-label="Loading activity" />}
      {entries && (
        <div className="overflow-hidden rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>When</TableHead>
                <TableHead>Who</TableHead>
                <TableHead>What</TableHead>
                {!companyId && <TableHead>Company</TableHead>}
              </TableRow>
            </TableHeader>
            <TableBody>
              {entries.map((entry) => (
                <TableRow key={entry.id} className="align-top">
                  <TableCell className="whitespace-nowrap text-muted-foreground tabular-nums">
                    <time dateTime={entry.created_at}>
                      {timeFormat.format(new Date(entry.created_at))}
                    </time>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {entry.actor_name ?? 'Not signed in'}
                  </TableCell>
                  <TableCell className="min-w-56">
                    {describeAction(entry.action)}: {entry.subject}
                    {describeDetails(entry.details).map((line) => (
                      <span key={line} className="block text-muted-foreground">
                        {line}
                      </span>
                    ))}
                  </TableCell>
                  {!companyId && (
                    <TableCell className="whitespace-nowrap">{entry.company_name ?? '–'}</TableCell>
                  )}
                </TableRow>
              ))}
              {entries.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4} className="py-10 text-center text-muted-foreground">
                    No activity yet
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      )}
      {hasNextPage && (
        <Button
          variant="outline"
          className="mt-4"
          disabled={isFetchingNextPage}
          onClick={() => fetchNextPage()}
        >
          Show older activity
        </Button>
      )}
    </section>
  )
}
