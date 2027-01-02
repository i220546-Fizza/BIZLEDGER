import { Input, NativeSelect } from '@/components/ui/input'
import { SearchBox } from '@/features/records/list-controls'
import type { Filters, Labels } from './use-document-filters'

type Change = (name: string, value: string) => void

export function DateRange({
  filters,
  onChange,
}: {
  filters: Pick<Filters, 'date_from' | 'date_to'>
  onChange: Change
}) {
  const date = (name: 'date_from' | 'date_to', label: string) => (
    <label className="flex items-center gap-2 text-sm text-muted-foreground">
      {label}
      <Input
        type="date"
        className="w-auto"
        value={filters[name]}
        onChange={(event) => onChange(name, event.target.value)}
      />
    </label>
  )
  return (
    <>
      {date('date_from', 'From')}
      {date('date_to', 'To')}
    </>
  )
}

export function DocumentFilters({
  filters,
  searchLabel = 'Search number, PO or customer',
  statuses,
  kinds,
  kindLabel = 'Cash memo type',
  allKinds = 'All types',
  onChange,
}: {
  filters: Filters
  searchLabel?: string
  statuses?: Labels
  /** Left out where the list cannot be filtered by type. */
  kinds?: Labels
  kindLabel?: string
  allKinds?: string
  onChange: Change
}) {
  const select = (name: 'status' | 'kind', label: string, all: string, options: Labels) => (
    <NativeSelect
      aria-label={label}
      className="w-auto"
      value={filters[name]}
      onChange={(event) => onChange(name, event.target.value)}
    >
      <option value="">{all}</option>
      {Object.entries(options).map(([value, text]) => (
        <option key={value} value={value}>
          {text}
        </option>
      ))}
    </NativeSelect>
  )
  return (
    <div className="mb-4 flex flex-wrap items-end gap-3">
      <SearchBox
        label={searchLabel}
        value={filters.search}
        onChange={(value) => onChange('search', value)}
      />
      {statuses && select('status', 'Status', 'All statuses', statuses)}
      {kinds && select('kind', kindLabel, allKinds, kinds)}
      <DateRange filters={filters} onChange={onChange} />
    </div>
  )
}
