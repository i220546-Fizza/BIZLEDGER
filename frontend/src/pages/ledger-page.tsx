import { useParams } from 'react-router'
import { BackLink } from '@/components/back-link'
import { PageHeader } from '@/components/page-header'
import { CompanyRequired } from '@/features/companies/company-required'
import { ReportView } from '@/features/reports/report-view'

export function LedgerPage() {
  const { customerId = '' } = useParams()
  return (
    <CompanyRequired title="Customer ledger" permission="payments.view">
      {(company) => (
        <>
          <BackLink to={`/customers/${customerId}`}>Customer</BackLink>
          <PageHeader title="Customer ledger" description={company.name} />
          <ReportView path={`/companies/${company.id}/customers/${customerId}/ledger`} />
        </>
      )}
    </CompanyRequired>
  )
}
