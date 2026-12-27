import { SearchIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input, NativeSelect } from '@/components/ui/input'
import { PAGE_SIZE, type Status } from './use-list-params'

const TYPING_PAUSE_MS = 300

export function SearchBox({
  label,
  value,
  onChange,
}: {
  label: string
  value: string
  onChange: (value: string) => void
}) {
  const [text, setText] = useState(value)
  const [shown, setShown] = useState(value)
  if (value !== shown) {
    // The address changed, for example by clicking the page's link in the menu.
    setShown(value)
    setText(value)
  }

  useEffect(() => {
    if (text.trim() === value) return
    const timer = setTimeout(() => onChange(text.trim()), TYPING_PAUSE_MS)
    return () => clearTimeout(timer)
  }, [text, value, onChange])

  return (
    <div className="relative w-full sm:w-72">
      <SearchIcon
        aria-hidden
        className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <Input
        type="search"
        aria-label={label}
        placeholder={label}
        maxLength={200}
        value={text}
        onChange={(event) => setText(event.target.value)}
        className="pl-9"
      />
    </div>
  )
}

export function StatusFilter({
  value,
  onChange,
}: {
  value: Status
  onChange: (value: string) => void
}) {
  return (
    <NativeSelect
      aria-label="Status"
      className="w-auto"
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
      <option value="active">Active</option>
      <option value="inactive">Inactive</option>
      <option value="all">Active and inactive</option>
    </NativeSelect>
  )
}

export function Pagination({
  page,
  total,
  onChange,
}: {
  page: number
  total: number
  onChange: (page: number) => void
}) {
  const last = Math.max(1, Math.ceil(total / PAGE_SIZE))
  if (last === 1 && page === 1) return null
  return (
    <nav aria-label="Pages" className="mt-4 flex items-center gap-3 text-sm">
      <Button
        variant="outline"
        size="sm"
        disabled={page <= 1}
        onClick={() => onChange(Math.min(page - 1, last))}
      >
        Previous
      </Button>
      <span className="tabular-nums">
        Page {page} of {last}
      </span>
      <Button variant="outline" size="sm" disabled={page >= last} onClick={() => onChange(page + 1)}>
        Next
      </Button>
    </nav>
  )
}
