import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PasswordInput } from '@/components/ui/password-input'
import { AuthLayout } from '@/features/auth/auth-layout'
import { newPassword } from '@/features/auth/password-schema'
import { RecoveryCode } from '@/features/auth/recovery-code'
import { useSignInOptions } from '@/features/auth/use-sign-in-options'
import { api, apiVoid, errorMessage } from '@/lib/api'

export function ForgotPasswordPage() {
  const options = useSignInOptions()
  const [byEmail, setByEmail] = useState(false)

  return byEmail ? (
    <EmailForm onUseCode={() => setByEmail(false)} />
  ) : (
    <CodeForm onUseEmail={options.data?.email_reset ? () => setByEmail(true) : undefined} />
  )
}

const codeFormSchema = z
  .object({
    email: z.email('Enter your email address.'),
    recovery_code: z.string().trim().min(1, 'Enter your recovery code.'),
    password: newPassword,
    repeat: z.string(),
  })
  .refine((data) => data.password === data.repeat, {
    path: ['repeat'],
    message: 'The passwords do not match.',
  })

const resetSchema = z.object({ recovery_code: z.string() })

function CodeForm({ onUseEmail }: { onUseEmail?: () => void }) {
  const [nextCode, setNextCode] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(codeFormSchema),
    defaultValues: { email: '', recovery_code: '', password: '', repeat: '' },
  })
  const { errors, isSubmitting } = formState

  const submit = handleSubmit(async ({ email, recovery_code, password }) => {
    try {
      const body = { email, recovery_code, password }
      const options = { method: 'POST', body, anonymous: true } as const
      setNextCode((await api('/auth/reset-with-code', resetSchema, options)).recovery_code)
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  if (nextCode) {
    return (
      <AuthLayout title="Your password is changed">
        <Notice>Your old recovery code no longer works. This is your new one.</Notice>
        <RecoveryCode code={nextCode} />
        <Button asChild className="mt-6 w-full">
          <Link to="/login">I saved the code, go to sign in</Link>
        </Button>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Reset your password"
      description="Use the recovery code that you saved when you registered or created on Your account."
    >
      {errors.root && <Notice tone="problem">{errors.root.message}</Notice>}
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="Email" error={errors.email?.message}>
          <Input type="email" autoComplete="username" {...register('email')} />
        </Field>
        <Field label="Recovery code" error={errors.recovery_code?.message}>
          <Input
            autoComplete="off"
            spellCheck={false}
            className="font-mono"
            {...register('recovery_code')}
          />
        </Field>
        <Field
          label="New password"
          hint="At least 10 characters. A few unrelated words work well."
          error={errors.password?.message}
        >
          <PasswordInput autoComplete="new-password" {...register('password')} />
        </Field>
        <Field label="Repeat the password" error={errors.repeat?.message}>
          <PasswordInput autoComplete="new-password" {...register('repeat')} />
        </Field>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          Change password
        </Button>
      </form>
      <details className="mt-5 text-sm">
        <summary className="cursor-pointer text-primary underline underline-offset-2">
          I do not have a code
        </summary>
        <div className="mt-3 space-y-3">
          {onUseEmail && (
            <Button variant="outline" size="sm" onClick={onUseEmail}>
              Email me a link instead
            </Button>
          )}
          <p>
            <strong className="font-medium">Employees:</strong> ask your administrator for a
            password link.
          </p>
          <p>
            <strong className="font-medium">The owner:</strong> without the code, a new link can
            only be made on the computer that runs BizLedger. The README explains how, under
            &quot;People and passwords&quot;.
          </p>
        </div>
      </details>
      <BackToSignIn />
    </AuthLayout>
  )
}

const emailFormSchema = z.object({ email: z.email('Enter your email address.') })

function EmailForm({ onUseCode }: { onUseCode: () => void }) {
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(emailFormSchema),
    defaultValues: { email: '' },
  })
  const { errors, isSubmitting, isSubmitSuccessful } = formState

  const submit = handleSubmit(async (body) => {
    try {
      await apiVoid('/auth/forgot-password', { method: 'POST', body, anonymous: true })
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  return (
    <AuthLayout
      title="Reset your password"
      description="Enter your email address and we will send you a link to choose a new password."
    >
      {errors.root && <Notice tone="problem">{errors.root.message}</Notice>}
      {isSubmitSuccessful ? (
        <Notice tone="success">
          If an account uses that address, a link is on its way. It works for 1 hour.
        </Notice>
      ) : (
        <form onSubmit={submit} noValidate className="space-y-4">
          <Field label="Email" error={errors.email?.message}>
            <Input type="email" autoComplete="username" {...register('email')} />
          </Field>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            Send link
          </Button>
        </form>
      )}
      <Button variant="outline" size="sm" className="mt-5" onClick={onUseCode}>
        Use a recovery code instead
      </Button>
      <BackToSignIn />
    </AuthLayout>
  )
}

function BackToSignIn() {
  return (
    <p className="mt-5 text-sm">
      <Link to="/login" className="text-primary underline underline-offset-2">
        Back to sign in
      </Link>
    </p>
  )
}
