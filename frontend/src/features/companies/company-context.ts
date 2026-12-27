import { createContext, useContext } from 'react'
import type { Company } from './use-companies'

type CompanySelection = {
  companies: Company[]
  isPending: boolean
  /** null means "All companies". */
  selected: Company | null
  select: (companyId: string | null) => void
}

export const CompanyContext = createContext<CompanySelection | null>(null)

export function useCompanySelection() {
  const selection = useContext(CompanyContext)
  if (!selection) throw new Error('useCompanySelection needs a CompanyProvider above it')
  return selection
}
