import { Building2Icon, ChevronsUpDownIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useCompanySelection } from './company-context'

const ALL = 'all'

export function CompanySwitcher() {
  const { companies, isPending, selected, select } = useCompanySelection()

  let label = selected?.name ?? 'All companies'
  if (isPending) label = 'Loading companies'
  else if (companies.length === 0) label = 'No companies loaded'

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="outline"
          className="min-w-0 shrink justify-start sm:min-w-60"
          disabled={companies.length === 0}
          aria-label={`Company: ${label}`}
        >
          <Building2Icon className="text-olive" />
          <span className="truncate">{label}</span>
          <ChevronsUpDownIcon className="ml-auto text-muted-foreground" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-60">
        <DropdownMenuLabel>Show records for</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={selected?.id ?? ALL}
          onValueChange={(value) => select(value === ALL ? null : value)}
        >
          <DropdownMenuRadioItem value={ALL}>All companies</DropdownMenuRadioItem>
          {companies.map((company) => (
            <DropdownMenuRadioItem key={company.id} value={company.id}>
              {company.name}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
