import { Input, NativeSelect } from '@/components/ui/input'
import { SearchBox } from '@/features/records/list-controls'
import type { Filters, Labels } from './use-document-filters'

export function DocumentFilters({
  filters,
  statuses,
  kinds,
  onChange,
}: {
  filters: Filters
  statuses: Labels
  /** Left out where the list cannot be filtered by type. */
  kinds?: Labels
  onChange: (name: string, value: string) => void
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
    <div className="mb-4 flex flex-wrap items-end gap-3">
      <SearchBox
        label="Search number, PO or customer"
        value={filters.search}
        onChange={(value) => onChange('search', value)}
      />
      {select('status', 'Status', 'All statuses', statuses)}
      {kinds && select('kind', 'Invoice type', 'All types', kinds)}
      {date('date_from', 'From')}
      {date('date_to', 'To')}
    </div>
  )
}
