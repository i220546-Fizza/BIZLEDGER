import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/api'
import { can, useChangeLogo, useLogo, type Company } from './use-companies'

const MAX_BYTES = 2 * 1024 * 1024

export function CompanyLogo({ company }: { company: Company }) {
  const picker = useRef<HTMLInputElement>(null)
  const change = useChangeLogo(company.id)
  const [tooLarge, setTooLarge] = useState(false)
  const editable = can(company, 'company.edit')

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setTooLarge(file.size > MAX_BYTES)
    if (file.size <= MAX_BYTES) change.mutate(file)
  }

  const problem = tooLarge
    ? 'The logo must be 2 MB or smaller.'
    : change.error && errorMessage(change.error)

  return (
    <section aria-labelledby="logo-heading" className="rounded-lg border p-5">
      <h2 id="logo-heading" className="mb-4 text-sm font-semibold">
        Logo
      </h2>
      {problem && <Notice tone="problem">{problem}</Notice>}
      <div className="flex h-36 items-center justify-center rounded-md border border-dashed border-input bg-muted p-4">
        <LogoImage company={company} />
      </div>
      {editable && (
        <>
          <input
            ref={picker}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            aria-label="Logo file"
            onChange={choose}
          />
          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={change.isPending}
              onClick={() => picker.current?.click()}
            >
              {company.logo_version ? 'Replace logo' : 'Upload logo'}
            </Button>
            {company.logo_version && (
              <Button
                variant="ghost"
                size="sm"
                disabled={change.isPending}
                onClick={() => change.mutate(null)}
              >
                Remove
              </Button>
            )}
          </div>
          <p className="mt-3 text-xs text-muted-foreground">PNG, JPEG or WebP, up to 2 MB.</p>
        </>
      )}
    </section>
  )
}

function LogoImage({ company }: { company: Company }) {
  const { data: blob, error } = useLogo(company)
  const image = useRef<HTMLImageElement>(null)

  useEffect(() => {
    if (!blob || !image.current) return
    const url = URL.createObjectURL(blob)
    image.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [blob])

  if (!company.logo_version) return <p className="text-sm text-muted-foreground">No logo yet</p>
  if (error) return <p className="text-sm text-muted-foreground">The logo could not be loaded</p>
  return <img ref={image} alt={`${company.name} logo`} className="max-h-full max-w-full" />
}
