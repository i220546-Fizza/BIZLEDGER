import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Notice } from '@/components/notice'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { PageSection } from '@/features/documents/document-history'
import { Pagination } from '@/features/records/list-controls'
import { errorMessage } from '@/lib/api'
import { formatTime } from '@/lib/dates'
import {
  isUnderway,
  STATUSES,
  useEmails,
  useRefreshAfterSending,
  useRetryEmail,
  type Email,
} from './use-emails'

const PATHS = { invoice: 'invoices', quotation: 'quotations', receipt: 'payments' }
const TONES = { queued: 'neutral', sending: 'neutral', sent: 'good', failed: 'attention' } as const

/** The delivery log. */
export function EmailTable({
  companyId,
  emails,
  empty,
  showDocument = true,
}: {
  companyId: string
  emails: Email[]
  empty: string
  showDocument?: boolean
}) {
  const retry = useRetryEmail(companyId)
  return (
    <>
      {retry.error && <Notice tone="problem">{errorMessage(retry.error)}</Notice>}
      <div className="overflow-hidden rounded-lg border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>When</TableHead>
              {showDocument && <TableHead>Document</TableHead>}
              <TableHead>To</TableHead>
              <TableHead>Result</TableHead>
              <TableHead>
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {emails.map((email) => (
              <TableRow key={email.id} className="align-top">
                <TableCell className="whitespace-nowrap">
                  <time dateTime={email.created_at}>{formatTime(email.created_at)}</time>
                  <span className="block text-xs text-muted-foreground">
                    by {email.sender_name}
                  </span>
                </TableCell>
                {showDocument && (
                  <TableCell className="whitespace-nowrap">
                    <Link
                      to={`/${PATHS[email.document_type]}/${email.document_id}`}
                      className="font-medium text-primary underline-offset-2 hover:underline"
                    >
                      {email.document_number}
                    </Link>
                  </TableCell>
                )}
                <TableCell className="min-w-48">
                  <span className="break-all">{email.to.join(', ')}</span>
                  <details className="text-xs text-muted-foreground">
                    <summary className="cursor-pointer">{email.subject}</summary>
                    <p className="mt-1 whitespace-pre-line">{email.message}</p>
                  </details>
                </TableCell>
                <TableCell className="min-w-48">
                  <Badge tone={TONES[email.status]}>{STATUSES[email.status]}</Badge>
                  <Outcome email={email} />
                </TableCell>
                <TableCell className="text-right">
                  {email.status === 'failed' && (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={retry.isPending}
                      onClick={() => retry.mutate(email.id)}
                    >
                      Send again
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
            {emails.length === 0 && (
              <TableRow>
                <TableCell colSpan={5} className="py-10 text-center text-muted-foreground">
                  {empty}
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>
    </>
  )
}

function Outcome({ email }: { email: Email }) {
  return (
    <div className="mt-1 text-xs text-muted-foreground">
      {email.sent_at && <p>{formatTime(email.sent_at)}</p>}
      {email.last_error && <p>{email.last_error}</p>}
      {email.next_attempt_at && <p>Tried again at {formatTime(email.next_attempt_at)}</p>}
    </div>
  )
}

/** The emails about one document. */
export function DocumentEmails({
  companyId,
  documentId,
}: {
  companyId: string
  documentId: string
}) {
  const [page, setPage] = useState(1)
  const { data, error } = useEmails(companyId, { document_id: documentId, page })
  const refresh = useRefreshAfterSending()
  const underway = data?.items.some(isUnderway) ?? false
  const wasUnderway = useRef(false)

  useEffect(() => {
    if (wasUnderway.current && !underway) refresh()
    wasUnderway.current = underway
  }, [underway, refresh])

  return (
    <PageSection title="Emails">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && (
        <>
          <EmailTable
            companyId={companyId}
            emails={data.items}
            empty="Not emailed yet"
            showDocument={false}
          />
          <Pagination page={page} total={data.total} onChange={setPage} />
        </>
      )}
    </PageSection>
  )
}
