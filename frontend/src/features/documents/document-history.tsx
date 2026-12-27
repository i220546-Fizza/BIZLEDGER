import type { ReactNode } from 'react'
import { Notice } from '@/components/notice'
import { ActivityTable } from '@/features/activity/activity-table'
import { errorMessage } from '@/lib/api'
import { useDocumentHistory, type Resource } from './use-documents'

export function DocumentHistory(props: { companyId: string; resource: Resource; id: string }) {
  const { data, error } = useDocumentHistory(props.companyId, props.resource, props.id)
  return (
    <PageSection title="History">
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && <ActivityTable entries={data.entries} />}
    </PageSection>
  )
}

export function PageSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="mt-8">
      <h2 className="mb-3 text-base font-semibold">{title}</h2>
      {children}
    </section>
  )
}
