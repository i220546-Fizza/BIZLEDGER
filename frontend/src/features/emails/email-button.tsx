import { useState } from 'react'
import { MailIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { EmailDialog } from './email-dialog'
import type { DocumentRef } from './use-emails'

export function EmailButton({
  companyId,
  document,
  main = false,
}: {
  companyId: string
  document: DocumentRef
  main?: boolean
}) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button variant={main ? 'default' : 'outline'} onClick={() => setOpen(true)}>
        <MailIcon />
        Email to customer
      </Button>
      {open && (
        <EmailDialog companyId={companyId} document={document} onClose={() => setOpen(false)} />
      )}
    </>
  )
}
