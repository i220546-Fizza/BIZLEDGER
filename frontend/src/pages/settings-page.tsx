import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { useCompanySelection } from '@/features/companies/company-context'
import { can, type CompanySummary } from '@/features/companies/use-companies'
import { DocumentDesign } from '@/features/settings/document-design'
import { EmailSettings } from '@/features/settings/email-settings'
import { Numbering } from '@/features/settings/numbering'
import { TaxRates } from '@/features/settings/tax-rates'
import { useDocumentSettings } from '@/features/settings/use-settings'
import { SystemStatus } from '@/features/system/system-status'

export function SettingsPage() {
  const { selected, isPending } = useCompanySelection()
  return (
    <>
      <PageHeader title="Settings" description={selected?.name} />
      <div className="space-y-6">
        {selected && can(selected, 'invoices.view') && (
          <InvoiceSettings key={selected.id} company={selected} />
        )}
        {!selected && !isPending && (
          <Notice>Choose a company at the top to see its tax rates and cash memo settings.</Notice>
        )}
        <SystemStatus />
      </div>
    </>
  )
}

function InvoiceSettings({ company }: { company: CompanySummary }) {
  const { data: settings } = useDocumentSettings(company.id)
  const editable = can(company, 'settings.manage')
  return (
    <>
      <TaxRates companyId={company.id} editable={editable} />
      {editable && <Numbering companyId={company.id} />}
      {editable && <EmailSettings companyId={company.id} companyName={company.name} />}
      {settings && (
        <DocumentDesign companyId={company.id} settings={settings} editable={editable} />
      )}
    </>
  )
}
