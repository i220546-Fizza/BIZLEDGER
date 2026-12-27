import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Panel } from './panel'

export function RecentTable({
  title,
  columns,
  empty,
}: {
  title: string
  /** The last column holds an amount and is right-aligned. */
  columns: string[]
  empty: string
}) {
  return (
    <Panel title={title}>
      <Table>
        <TableHeader>
          <TableRow>
            {columns.map((column) => (
              <TableHead key={column} className="last:text-right">
                {column}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            <TableCell
              colSpan={columns.length}
              className="py-10 text-center text-muted-foreground"
            >
              {empty}
            </TableCell>
          </TableRow>
        </TableBody>
      </Table>
    </Panel>
  )
}
