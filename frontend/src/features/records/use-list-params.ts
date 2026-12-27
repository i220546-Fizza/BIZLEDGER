import { useSearchParams } from 'react-router'

export const PAGE_SIZE = 25

const STATUSES = ['active', 'inactive', 'all'] as const
export type Status = (typeof STATUSES)[number]

/**
 * Search, filters and page of a record list. They live in the address, so going
 * back from a record returns to the same list.
 */
export function useListParams() {
  const [params, setParams] = useSearchParams()

  /** Change a filter and return to the first page. Empty removes it. */
  function setFilter(name: string, value: string) {
    setParams(
      (old) => {
        const next = new URLSearchParams(old)
        if (value) next.set(name, value)
        else next.delete(name)
        next.delete('page')
        return next
      },
      { replace: true },
    )
  }

  function setPage(page: number) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set('page', String(page))
      return next
    })
  }

  return {
    search: params.get('search') ?? '',
    status: STATUSES.find((status) => status === params.get('status')) ?? 'active',
    category: params.get('category') ?? '',
    page: Math.max(1, Math.trunc(Number(params.get('page'))) || 1),
    setFilter,
    setPage,
  }
}

/** Build the query string for the API. */
export function listQuery(values: Record<string, string | number>): string {
  const entries = Object.entries(values).filter(([, value]) => value !== '')
  return new URLSearchParams(entries.map(([name, value]) => [name, String(value)])).toString()
}
