import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { api, errorMessage } from '@/lib/api'
import { useAuth, useUser } from './auth-context'
import { RecoveryCode } from './recovery-code'

const codeSchema = z.object({ recovery_code: z.string() })

/** On the account page: create a recovery code, or replace a lost one. */
export function RecoveryCodeSection() {
  const user = useUser()
  const { reloadUser } = useAuth()
  const [password, setPassword] = useState('')
  const create = useMutation({
    mutationFn: () =>
      api('/auth/recovery-code', codeSchema, {
        method: 'POST',
        body: { current_password: password },
      }),
    onSuccess: () => {
      setPassword('')
      void reloadUser()
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <section aria-labelledby="recovery-code" className="max-w-md rounded-lg border p-5">
      <h2 id="recovery-code" className="mb-4 text-sm font-semibold">
        If you forget your password
      </h2>
      {create.data ? (
        <RecoveryCode code={create.data.recovery_code} />
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {create.error && <Notice tone="problem">{errorMessage(create.error)}</Notice>}
          <p className="text-sm text-muted-foreground">
            {user.has_recovery_code
              ? 'You have a recovery code for a forgotten password. If you lost it, create a new one. The old one then stops working.'
              : 'With a recovery code you can set a new password yourself if you forget yours.'}
          </p>
          <Field label="Your password">
            <Input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </Field>
          <Button type="submit" disabled={!password || create.isPending}>
            {user.has_recovery_code ? 'Create a new code' : 'Create recovery code'}
          </Button>
        </form>
      )}
    </section>
  )
}
