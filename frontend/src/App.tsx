import { Route, Routes } from 'react-router'
import { AppLayout } from '@/components/layout/app-layout'
import { RequireAuth } from '@/features/auth/require-auth'
import { CompanyProvider } from '@/features/companies/company-provider'
import { AccountPage } from '@/pages/account-page'
import { CompaniesPage } from '@/pages/companies-page'
import { CompanyPage } from '@/pages/company-page'
import { CustomerPage } from '@/pages/customer-page'
import { CustomersPage } from '@/pages/customers-page'
import { DashboardPage } from '@/pages/dashboard-page'
import { EmployeesPage } from '@/pages/employees-page'
import { ForgotPasswordPage } from '@/pages/forgot-password-page'
import { InvoiceEditPage } from '@/pages/invoice-edit-page'
import { InvoicePage } from '@/pages/invoice-page'
import { InvoicesPage } from '@/pages/invoices-page'
import { LoginPage } from '@/pages/login-page'
import { NotFoundPage } from '@/pages/not-found-page'
import { PlannedPage } from '@/pages/planned-page'
import { ProductsPage } from '@/pages/products-page'
import { QuotationEditPage } from '@/pages/quotation-edit-page'
import { QuotationPage } from '@/pages/quotation-page'
import { QuotationsPage } from '@/pages/quotations-page'
import { SetPasswordPage } from '@/pages/set-password-page'
import { SettingsPage } from '@/pages/settings-page'

const PLANNED = [
  {
    path: 'payments',
    title: 'Payments',
    milestone: 6,
    scope: 'Full and partial payments, receipts and outstanding balances.',
  },
  {
    path: 'reports',
    title: 'Reports',
    milestone: 6,
    scope: 'Sales, tax, receivables and quotation reports with CSV and PDF export.',
  },
]

export function App() {
  return (
    <Routes>
      <Route path="login" element={<LoginPage />} />
      <Route path="forgot-password" element={<ForgotPasswordPage />} />
      <Route path="set-password" element={<SetPasswordPage />} />
      <Route element={<RequireAuth />}>
        <Route
          element={
            <CompanyProvider>
              <AppLayout />
            </CompanyProvider>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="companies" element={<CompaniesPage />} />
          <Route path="companies/:companyId" element={<CompanyPage />} />
          <Route path="invoices" element={<InvoicesPage />} />
          <Route path="invoices/new" element={<InvoiceEditPage />} />
          <Route path="invoices/:invoiceId" element={<InvoicePage />} />
          <Route path="invoices/:invoiceId/edit" element={<InvoiceEditPage />} />
          <Route path="quotations" element={<QuotationsPage />} />
          <Route path="quotations/new" element={<QuotationEditPage />} />
          <Route path="quotations/:quotationId" element={<QuotationPage />} />
          <Route path="quotations/:quotationId/edit" element={<QuotationEditPage />} />
          <Route path="customers" element={<CustomersPage />} />
          <Route path="customers/new" element={<CustomerPage />} />
          <Route path="customers/:customerId" element={<CustomerPage />} />
          <Route path="products" element={<ProductsPage />} />
          <Route path="employees" element={<EmployeesPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="account" element={<AccountPage />} />
          {PLANNED.map(({ path, ...page }) => (
            <Route key={path} path={path} element={<PlannedPage {...page} />} />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
