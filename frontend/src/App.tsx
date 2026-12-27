import { Route, Routes } from 'react-router'
import { AppLayout } from '@/components/layout/app-layout'
import { CompaniesPage } from '@/pages/companies-page'
import { DashboardPage } from '@/pages/dashboard-page'
import { NotFoundPage } from '@/pages/not-found-page'
import { PlannedPage } from '@/pages/planned-page'
import { SettingsPage } from '@/pages/settings-page'

const PLANNED = [
  {
    path: 'invoices',
    title: 'Invoices',
    milestone: 4,
    scope: 'Sales tax and non-tax invoices, approval, PDF, printing and credit notes.',
  },
  {
    path: 'quotations',
    title: 'Quotations',
    milestone: 5,
    scope: 'Quotations with PDF, and conversion of accepted quotations into invoices.',
  },
  {
    path: 'payments',
    title: 'Payments',
    milestone: 6,
    scope: 'Full and partial payments, receipts and outstanding balances.',
  },
  {
    path: 'customers',
    title: 'Customers',
    milestone: 3,
    scope: 'Customer records with tax numbers and addresses, kept separate for each company.',
  },
  {
    path: 'products',
    title: 'Products & Services',
    milestone: 3,
    scope: 'A catalogue for each company with units, default prices and tax categories.',
  },
  {
    path: 'reports',
    title: 'Reports',
    milestone: 6,
    scope: 'Sales, tax, receivables and quotation reports with CSV and PDF export.',
  },
  {
    path: 'employees',
    title: 'Employees',
    milestone: 2,
    scope: 'Employee accounts, and a role for each company they work with.',
  },
]

export function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="companies" element={<CompaniesPage />} />
        <Route path="settings" element={<SettingsPage />} />
        {PLANNED.map(({ path, ...page }) => (
          <Route key={path} path={path} element={<PlannedPage {...page} />} />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
