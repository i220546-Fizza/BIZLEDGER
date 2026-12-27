import type { ReactNode } from 'react'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { useCompanySelection } from './company-context'
import { can, type CompanySummary, type Permission } from './use-companies'

/** Shows a page's content once one company is chosen and the role allows it. */
export function CompanyRequired({
  title,
  permission,
  children,
}: {
  title: string
  permission: Permission
  children: (company: CompanySummary) => ReactNode
}) {
  const { selected, isPending } = useCompanySelection()

  if (selected && can(selected, permission)) return children(selected)
  return (
    <>
      <PageHeader title={title} description={selected?.name} />
      {isPending ? (
        <Skeleton className="h-36" role="status" aria-label="Loading" />
      ) : (
        <Notice>
          {selected
            ? 'Your role does not include this page.'
            : 'Each company has its own records. Choose a company at the top to continue.'}
        </Notice>
      )}
    </>
  )
}
