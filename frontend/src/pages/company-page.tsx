import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { useUser } from '@/features/auth/auth-context'
import { CompanyDetailsForm } from '@/features/companies/company-details-form'
import { CompanyLogo } from '@/features/companies/company-logo'
import { can, useCompany, useSetCompanyActive, type Company } from '@/features/companies/use-companies'
import { errorMessage } from '@/lib/api'

export function CompanyPage() {
  const { companyId = '' } = useParams()
  const { data: company, error, isPending } = useCompany(companyId)
  const user = useUser()

  if (isPending) return <Skeleton className="h-96" role="status" aria-label="Loading company" />
  if (error) {
    return (
      <>
        <PageHeader title="Company" />
        <Notice tone="problem">{errorMessage(error)}</Notice>
        <Button asChild variant="outline">
          <Link to="/companies">Back to companies</Link>
        </Button>
      </>
    )
  }

  return (
    <>
      <PageHeader
        title={company.name}
        description={
          can(company, 'company.edit')
            ? 'These details will appear on invoices, cash memos and quotations.'
            : 'Only a company admin can change these details.'
        }
        action={user.is_super_admin && <CompanyStatus company={company} />}
      />
      {!company.is_active && (
        <Notice>This company is inactive. Only super admins can open it.</Notice>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_18rem]">
        <CompanyDetailsForm key={company.id} company={company} />
        <CompanyLogo company={company} />
      </div>
    </>
  )
}

function CompanyStatus({ company }: { company: Company }) {
  const [confirming, setConfirming] = useState(false)
  const setActive = useSetCompanyActive(company.id)

  if (!company.is_active) {
    return (
      <Button variant="outline" disabled={setActive.isPending} onClick={() => setActive.mutate(true)}>
        Activate company
      </Button>
    )
  }
  return (
    <>
      <Button variant="outline" onClick={() => setConfirming(true)}>
        Deactivate company
      </Button>
      <Dialog
        open={confirming}
        onClose={() => setConfirming(false)}
        title={`Deactivate ${company.name}?`}
        description="Its employees lose access to it until you activate it again. Nothing is deleted."
      >
        {setActive.error && <Notice tone="problem">{errorMessage(setActive.error)}</Notice>}
        <Button
          disabled={setActive.isPending}
          onClick={() => setActive.mutate(false, { onSuccess: () => setConfirming(false) })}
        >
          Deactivate company
        </Button>
      </Dialog>
    </>
  )
}
