import { DownloadIcon } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { DateRange } from '@/features/documents/document-filters'
import { useDocumentFilters } from '@/features/documents/use-document-filters'
import { listQuery } from '@/features/records/use-list-params'
import { apiBlob, errorMessage } from '@/lib/api'
import { today } from '@/lib/dates'
import { download } from '@/lib/files'
import { ReportTable } from './report-table'
import { useReport } from './use-report'

/** One report with its dates, table and downloads. The path is that of the API. */
export function ReportView({ path, children }: { path: string; children?: ReactNode }) {
  const { filters, setFilter } = useDocumentFilters({})
  const { date_from, date_to } = filters
  const dates = { date_from, date_to }
  const { data, error, isPending } = useReport(`${path}?${listQuery(dates)}`)

  return (
    <>
      <div className="mb-4 flex flex-wrap items-end gap-3">
        {children}
        <DateRange filters={filters} onChange={setFilter} />
        <QuickDates />
      </div>
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {isPending && <Skeleton className="h-56" role="status" aria-label="Loading report" />}
      {data && (
        <>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold">
              {data.title}
              <span className="block text-sm font-normal text-muted-foreground">
                {data.subject}
              </span>
            </h2>
            <Downloads path={path} dates={dates} name={data.title.toLowerCase()} />
          </div>
          <ReportTable report={data} />
          <p className="mt-3 max-w-prose text-sm text-muted-foreground">{data.note}</p>
        </>
      )}
    </>
  )
}

function QuickDates() {
  const [, setParams] = useSearchParams()
  const [year, month] = today().split('-')
  const choose = (date_from: string) =>
    setParams(
      (old) => {
        const next = new URLSearchParams(old)
        next.delete('date_from')
        next.delete('date_to')
        if (date_from) next.set('date_from', date_from)
        return next
      },
      { replace: true },
    )
  return (
    <div className="flex gap-1">
      {[
        ['This month', `${year}-${month}-01`],
        ['This year', `${year}-01-01`],
        ['All dates', ''],
      ].map(([label, start]) => (
        <Button key={label} variant="ghost" size="sm" onClick={() => choose(start)}>
          {label}
        </Button>
      ))}
    </div>
  )
}

function Downloads({
  path,
  dates,
  name,
}: {
  path: string
  dates: Record<string, string>
  name: string
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function save(format: 'csv' | 'pdf') {
    setBusy(true)
    setError(null)
    try {
      const file = await apiBlob(`${path}?${listQuery({ ...dates, format })}`)
      const url = URL.createObjectURL(file)
      download(url, name, format)
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (cause) {
      setError(cause)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <div className="flex gap-2">
        {(['csv', 'pdf'] as const).map((format) => (
          <Button
            key={format}
            variant="outline"
            size="sm"
            disabled={busy}
            onClick={() => save(format)}
          >
            <DownloadIcon />
            {format.toUpperCase()}
          </Button>
        ))}
      </div>
      {error !== null && (
        <p role="alert" className="mt-1 text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
    </div>
  )
}
