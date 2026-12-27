import { useInfiniteQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api, errorMessage } from '@/lib/api'
import { ActivityTable } from './activity-table'
import { entrySchema } from './entry'

const pageSchema = z.object({
  entries: z.array(entrySchema),
  next_before: z.uuid().nullable(),
})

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
      {entries && <ActivityTable entries={entries} showCompany={!companyId} />}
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
