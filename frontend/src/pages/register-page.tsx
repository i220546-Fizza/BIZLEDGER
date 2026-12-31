import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { useAuth } from '@/features/auth/auth-context'
import { AuthLayout } from '@/features/auth/auth-layout'
import { newPassword } from '@/features/auth/password-schema'
import { useRegistration } from '@/features/auth/use-registration'
import { errorMessage } from '@/lib/api'

export function RegisterPage() {
  const { status } = useAuth()
  const { data, error, refetch } = useRegistration()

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
  return data.open ? <RegisterForm /> : <RegistrationClosed />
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

function RegisterForm() {
  const { register: createAccount } = useAuth()
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { full_name: '', email: '', password: '', repeat: '' },
  })
  const { errors, isSubmitting } = formState

  const submit = handleSubmit(async ({ full_name, email, password }) => {
    try {
      await createAccount({ full_name, email, password })
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  return (
    <AuthLayout
      title="Register"
      description="This is the owner's account. It can open every company and add employees."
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
          <Input type="password" autoComplete="new-password" {...register('password')} />
        </Field>
        <Field label="Repeat the password" error={errors.repeat?.message}>
          <Input type="password" autoComplete="new-password" {...register('repeat')} />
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

function RegistrationClosed() {
  return (
    <AuthLayout title="Registration is closed">
      <div className="space-y-4 text-sm">
        <p>
          Only the first account on a new installation can be registered here. After that, an
          administrator adds people under Employees.
        </p>
        <p>
          <strong className="font-medium">You are an employee:</strong> ask your administrator to
          add you.
        </p>
        <div className="space-y-2">
          <p>
            <strong className="font-medium">You are the owner and cannot sign in:</strong> on the
            computer that runs BizLedger, open its folder in a terminal and run this to get a new
            password link. Your data is not affected.
          </p>
          <pre className="whitespace-pre-wrap rounded-md bg-muted px-3 py-2 font-mono text-xs">
            docker compose exec backend python -m app.cli password-link
          </pre>
        </div>
      </div>
      <Button asChild className="mt-6">
        <Link to="/login">Go to sign in</Link>
      </Button>
    </AuthLayout>
  )
}
