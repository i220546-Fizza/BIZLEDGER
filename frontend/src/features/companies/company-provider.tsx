import { useMemo, useState, type ReactNode } from 'react'
import { CompanyContext } from './company-context'
import { useCompanies } from './use-companies'

const STORAGE_KEY = 'bizledger.company'

/**
 * Holds which company the user is looking at. This is only a view preference:
 * the server decides what a user may read, whatever is selected here.
 */
export function CompanyProvider({ children }: { children: ReactNode }) {
  const { data, isPending } = useCompanies()
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem(STORAGE_KEY))

  const value = useMemo(() => {
    const companies = data ?? []
    return {
      companies,
      isPending,
      // With one company there is nothing to choose. A remembered company that is
      // no longer available falls back to all companies.
      selected:
        companies.length === 1
          ? companies[0]
          : (companies.find((company) => company.id === selectedId) ?? null),
      select(companyId: string | null) {
        setSelectedId(companyId)
        if (companyId) localStorage.setItem(STORAGE_KEY, companyId)
        else localStorage.removeItem(STORAGE_KEY)
      },
    }
  }, [data, isPending, selectedId])

  return <CompanyContext value={value}>{children}</CompanyContext>
}
