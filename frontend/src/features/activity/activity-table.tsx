import type { z } from 'zod'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatTime } from '@/lib/dates'
import type { entrySchema } from './entry'
import { describeAction, describeDetails } from './describe'

export function ActivityTable({
  entries,
  showCompany = false,
}: {
  entries: z.infer<typeof entrySchema>[]
  showCompany?: boolean
}) {
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>When</TableHead>
            <TableHead>Who</TableHead>
            <TableHead>What</TableHead>
            {showCompany && <TableHead>Company</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {entries.map((entry) => (
            <TableRow key={entry.id} className="align-top">
              <TableCell className="whitespace-nowrap text-muted-foreground tabular-nums">
                <time dateTime={entry.created_at}>
                  {formatTime(entry.created_at)}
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
              {showCompany && (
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
  )
}
