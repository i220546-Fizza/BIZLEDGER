import { createContext, useContext } from 'react'
import type { CompanySummary } from './use-companies'

type CompanySelection = {
  companies: CompanySummary[]
  isPending: boolean
  /** null means "All companies". */
  selected: CompanySummary | null
  select: (companyId: string | null) => void
}

export const CompanyContext = createContext<CompanySelection | null>(null)

export function useCompanySelection() {
  const selection = useContext(CompanyContext)
  if (!selection) throw new Error('useCompanySelection needs a CompanyProvider above it')
  return selection
}
