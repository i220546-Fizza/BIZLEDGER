import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

/** Shows a new recovery code, which the server cannot show again. */
export function RecoveryCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false)

  async function copy() {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
    } catch {
      // Clipboard access can be refused; the code can still be selected by hand.
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm">
        Write this code down and keep it somewhere safe. If you forget your password, you can set a
        new one with it. It is shown only now.
      </p>
      <Field
        label="Recovery code"
        hint="Keep it private. Anyone who has it and knows your email can open your account."
      >
        <Input
          readOnly
          value={code}
          className="font-mono"
          onFocus={(event) => event.target.select()}
        />
      </Field>
      <Button variant="outline" onClick={copy}>
        {copied ? 'Copied' : 'Copy code'}
      </Button>
    </div>
  )
}
