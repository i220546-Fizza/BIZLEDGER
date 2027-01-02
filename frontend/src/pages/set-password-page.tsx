import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { PasswordInput } from '@/components/ui/password-input'
import { AuthLayout } from '@/features/auth/auth-layout'
import { newPassword } from '@/features/auth/password-schema'
import { apiVoid, errorMessage } from '@/lib/api'

const schema = z
  .object({ password: newPassword, repeat: z.string() })
  .refine((data) => data.password === data.repeat, {
    path: ['repeat'],
    message: 'The passwords do not match.',
  })

export function SetPasswordPage() {
  const { hash } = useLocation()
  const navigate = useNavigate()
  const [token] = useState(() => new URLSearchParams(hash.slice(1)).get('token'))
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { password: '', repeat: '' },
  })
  const { errors, isSubmitting } = formState

  useEffect(() => {
    // Take the one-time token out of the address bar and browser history.
    if (hash) navigate('/set-password', { replace: true })
  }, [hash, navigate])

  const submit = handleSubmit(async ({ password }) => {
    try {
      const body = { token, password }
      await apiVoid('/auth/set-password', { method: 'POST', body, anonymous: true })
      navigate('/login', { replace: true, state: { passwordSet: true } })
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  if (!token) {
    return (
      <AuthLayout title="This link is not complete">
        <p className="mb-5 text-sm text-muted-foreground">
          Open the whole link from your email, or ask your administrator for a new one.
        </p>
        <Button asChild variant="outline">
          <Link to="/login">Go to sign in</Link>
        </Button>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Choose a password">
      {errors.root && <Notice tone="problem">{errors.root.message}</Notice>}
      <form onSubmit={submit} noValidate className="space-y-4">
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
          Save password
        </Button>
      </form>
    </AuthLayout>
  )
}
