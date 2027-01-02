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
import { EmailsPage } from '@/pages/emails-page'
import { EmployeesPage } from '@/pages/employees-page'
import { ForgotPasswordPage } from '@/pages/forgot-password-page'
import { InvoiceEditPage } from '@/pages/invoice-edit-page'
import { InvoicePage } from '@/pages/invoice-page'
import { InvoicesPage } from '@/pages/invoices-page'
import { LedgerPage } from '@/pages/ledger-page'
import { LoginPage } from '@/pages/login-page'
import { NotFoundPage } from '@/pages/not-found-page'
import { PaymentNewPage } from '@/pages/payment-new-page'
import { PaymentPage } from '@/pages/payment-page'
import { PaymentsPage } from '@/pages/payments-page'
import { ProductsPage } from '@/pages/products-page'
import { QuotationEditPage } from '@/pages/quotation-edit-page'
import { QuotationPage } from '@/pages/quotation-page'
import { QuotationsPage } from '@/pages/quotations-page'
import { RegisterPage } from '@/pages/register-page'
import { ReportsPage } from '@/pages/reports-page'
import { SetPasswordPage } from '@/pages/set-password-page'
import { SettingsPage } from '@/pages/settings-page'

const SALES = [
  ['invoices', 'sales_tax'],
  ['cash-memos', 'non_tax'],
] as const

export function App() {
  return (
    <Routes>
      <Route path="login" element={<LoginPage />} />
      <Route path="register" element={<RegisterPage />} />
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
          {SALES.map(([path, kind]) => (
            <Route key={path} path={path}>
              <Route index element={<InvoicesPage key={kind} kind={kind} />} />
              <Route path="new" element={<InvoiceEditPage key={kind} kind={kind} />} />
              <Route path=":invoiceId" element={<InvoicePage kind={kind} />} />
              <Route path=":invoiceId/edit" element={<InvoiceEditPage kind={kind} />} />
            </Route>
          ))}
          <Route path="quotations" element={<QuotationsPage />} />
          <Route path="quotations/new" element={<QuotationEditPage />} />
          <Route path="quotations/:quotationId" element={<QuotationPage />} />
          <Route path="quotations/:quotationId/edit" element={<QuotationEditPage />} />
          <Route path="payments" element={<PaymentsPage />} />
          <Route path="payments/new" element={<PaymentNewPage />} />
          <Route path="payments/:paymentId" element={<PaymentPage />} />
          <Route path="emails" element={<EmailsPage />} />
          <Route path="customers" element={<CustomersPage />} />
          <Route path="customers/new" element={<CustomerPage />} />
          <Route path="customers/:customerId" element={<CustomerPage />} />
          <Route path="customers/:customerId/ledger" element={<LedgerPage />} />
          <Route path="products" element={<ProductsPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="employees" element={<EmployeesPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="account" element={<AccountPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
