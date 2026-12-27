import { useSearchParams } from 'react-router'
import { useListParams } from '@/features/records/use-list-params'

export type Labels = Record<string, string>
export type Filters = Record<'search' | 'status' | 'kind' | 'date_from' | 'date_to', string>

/** The filters of a document list, kept in the address. Unknown values are ignored. */
export function useDocumentFilters(statuses: Labels, kinds: Labels = {}) {
  const { search, page, setFilter, setPage } = useListParams()
  const [params] = useSearchParams()
  const known = (name: string, options: Labels) => {
    const value = params.get(name) ?? ''
    return value in options ? value : ''
  }
  const day = (name: string) => {
    const value = params.get(name) ?? ''
    return /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : ''
  }
  const filters: Filters = {
    search,
    status: known('status', statuses),
    kind: known('kind', kinds),
    date_from: day('date_from'),
    date_to: day('date_to'),
  }
  return { filters, page, setFilter, setPage }
}
