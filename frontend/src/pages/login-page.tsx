import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PasswordInput } from '@/components/ui/password-input'
import { useAuth } from '@/features/auth/auth-context'
import { AuthLayout } from '@/features/auth/auth-layout'
import { useSignInOptions } from '@/features/auth/use-sign-in-options'
import { errorMessage } from '@/lib/api'

const schema = z.object({
  email: z.email('Enter your email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

export function LoginPage() {
  const { status, signIn } = useAuth()
  const options = useSignInOptions()
  const location = useLocation()
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { email: '', password: '' },
  })
  const { errors, isSubmitting } = formState
  const state = location.state as { from?: string; passwordSet?: boolean } | null

  if (status === 'signed-in') return <Navigate to={state?.from ?? '/'} replace />

  const submit = handleSubmit(async ({ email, password }) => {
    try {
      await signIn(email, password)
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  return (
    <AuthLayout title="Sign in">
      {state?.passwordSet && (
        <Notice tone="success">Your password is set. Sign in to continue.</Notice>
      )}
      {options.data?.first_account && options.data.registration_open && (
        <Notice>
          BizLedger has no account yet.{' '}
          <Link to="/register" className="font-medium underline underline-offset-2">
            Register the owner&apos;s account
          </Link>{' '}
          to begin.
        </Notice>
      )}
      {errors.root && <Notice tone="problem">{errors.root.message}</Notice>}
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="Email" error={errors.email?.message}>
          <Input type="email" autoComplete="username" {...register('email')} />
        </Field>
        <Field label="Password" error={errors.password?.message}>
          <PasswordInput autoComplete="current-password" {...register('password')} />
        </Field>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          Sign in
        </Button>
      </form>
      <div className="mt-5 flex flex-wrap justify-between gap-x-4 gap-y-2 text-sm">
        <Link to="/forgot-password" className="text-primary underline underline-offset-2">
          Forgot your password?
        </Link>
        <span>
          No account?{' '}
          <Link to="/register" className="text-primary underline underline-offset-2">
            Register
          </Link>
        </span>
      </div>
    </AuthLayout>
  )
}
