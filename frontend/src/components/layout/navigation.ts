import {
  BanknoteIcon,
  BarChart3Icon,
  Building2Icon,
  FileTextIcon,
  LayoutDashboardIcon,
  MailIcon,
  PackageIcon,
  ReceiptTextIcon,
  SettingsIcon,
  UserCogIcon,
  UsersIcon,
  WalletIcon,
  type LucideIcon,
} from 'lucide-react'

type NavigationItem = { label: string; path: string; icon: LucideIcon }

export const navigation: { heading?: string; items: NavigationItem[] }[] = [
  {
    items: [
      { label: 'Dashboard', path: '/', icon: LayoutDashboardIcon },
      { label: 'Companies', path: '/companies', icon: Building2Icon },
    ],
  },
  {
    heading: 'Sales',
    items: [
      { label: 'Sales tax invoices', path: '/invoices', icon: ReceiptTextIcon },
      { label: 'Cash memos', path: '/cash-memos', icon: BanknoteIcon },
      { label: 'Quotations', path: '/quotations', icon: FileTextIcon },
      { label: 'Payments', path: '/payments', icon: WalletIcon },
      { label: 'Emails', path: '/emails', icon: MailIcon },
    ],
  },
  {
    heading: 'Records',
    items: [
      { label: 'Customers', path: '/customers', icon: UsersIcon },
      { label: 'Products & Services', path: '/products', icon: PackageIcon },
      { label: 'Reports', path: '/reports', icon: BarChart3Icon },
    ],
  },
  {
    heading: 'Administration',
    items: [
      { label: 'Employees', path: '/employees', icon: UserCogIcon },
      { label: 'Settings', path: '/settings', icon: SettingsIcon },
    ],
  },
]
