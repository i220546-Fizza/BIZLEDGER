import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PasswordInput } from '@/components/ui/password-input'
import { useAuth } from '@/features/auth/auth-context'
import { AuthLayout } from '@/features/auth/auth-layout'
import { newPassword } from '@/features/auth/password-schema'
import { RecoveryCode } from '@/features/auth/recovery-code'
import { useSignInOptions } from '@/features/auth/use-sign-in-options'
import { errorMessage } from '@/lib/api'

export function RegisterPage() {
  const { status } = useAuth()
  const { data, error, refetch } = useSignInOptions()

  if (status === 'signed-in') return <Navigate to="/" replace />
  if (error) {
    return (
      <AuthLayout title="Register">
        <Notice tone="problem">{errorMessage(error)}</Notice>
        <Button onClick={() => refetch()}>Try again</Button>
      </AuthLayout>
    )
  }
  if (!data) {
    return (
      <AuthLayout title="Register">
        <p role="status" className="text-sm text-muted-foreground">
          Checking whether registration is open
        </p>
      </AuthLayout>
    )
  }
  return data.registration_open ? (
    <RegisterForm isOwner={data.first_account} />
  ) : (
    <RegistrationClosed />
  )
}

const schema = z
  .object({
    full_name: z.string().trim().min(1, 'Enter your name.').max(200, 'Use at most 200 characters.'),
    email: z.email('Enter your email address.'),
    password: newPassword,
    repeat: z.string(),
  })
  .refine((data) => data.password === data.repeat, {
    path: ['repeat'],
    message: 'The passwords do not match.',
  })

function RegisterForm({ isOwner }: { isOwner: boolean }) {
  const [created, setCreated] = useState<{ recoveryCode: string; enter: () => void } | null>(null)
  const { register: createAccount } = useAuth()
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { full_name: '', email: '', password: '', repeat: '' },
  })
  const { errors, isSubmitting } = formState

  const submit = handleSubmit(async ({ full_name, email, password }) => {
    try {
      setCreated(await createAccount({ full_name, email, password }))
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  if (created) {
    return (
      <AuthLayout title="Your account is ready">
        <RecoveryCode code={created.recoveryCode} />
        <Button className="mt-6 w-full" onClick={created.enter}>
          I saved the code, open BizLedger
        </Button>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Register"
      description={
        isOwner
          ? "This is the owner's account. It can open every company and add employees."
          : 'You will see company records after an administrator gives you access.'
      }
    >
      {errors.root && <Notice tone="problem">{errors.root.message}</Notice>}
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label="Full name" error={errors.full_name?.message}>
          <Input autoComplete="name" {...register('full_name')} />
        </Field>
        <Field
          label="Email"
          hint="You sign in with this. It cannot be changed later."
          error={errors.email?.message}
        >
          <Input type="email" autoComplete="username" {...register('email')} />
        </Field>
        <Field
          label="Password"
          hint="At least 10 characters. A few unrelated words work well."
          error={errors.password?.message}
        >
          <PasswordInput autoComplete="new-password" {...register('password')} />
        </Field>
        <Field label="Repeat the password" error={errors.repeat?.message}>
          <PasswordInput autoComplete="new-password" {...register('repeat')} />
        </Field>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          Create account
        </Button>
      </form>
      <p className="mt-5 text-sm">
        Already have an account?{' '}
        <Link to="/login" className="text-primary underline underline-offset-2">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  )
}

/** Only on a public server that has no owner yet. */
function RegistrationClosed() {
  return (
    <AuthLayout
      title="Registration is not open yet"
      description="The owner's account has to be created on the server first. The deployment guide explains how."
    >
      <Button asChild>
        <Link to="/login">Go to sign in</Link>
      </Button>
    </AuthLayout>
  )
}
