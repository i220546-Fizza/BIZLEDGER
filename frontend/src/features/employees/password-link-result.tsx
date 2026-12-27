import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import type { PasswordLink } from './use-employees'

export function PasswordLinkResult({ email, result }: { email: string; result: PasswordLink }) {
  const [copied, setCopied] = useState(false)

  if (!result.link) return <p className="text-sm">A password link was emailed to {email}.</p>

  const link = result.link
  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      setCopied(true)
    } catch {
      // Clipboard access can be refused; the link can still be selected by hand.
    }
  }

  return (
    <div className="space-y-4">
      <Field
        label="Password link"
        hint="Send it privately to this person only. It works once, and is not shown again."
      >
        <Input readOnly value={link} onFocus={(event) => event.target.select()} />
      </Field>
      <Button onClick={copy}>{copied ? 'Copied' : 'Copy link'}</Button>
    </div>
  )
}
