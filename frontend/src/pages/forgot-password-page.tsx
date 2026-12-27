import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { AuthLayout } from '@/features/auth/auth-layout'
import { apiVoid, errorMessage } from '@/lib/api'

const schema = z.object({ email: z.email('Enter your email address.') })

export function ForgotPasswordPage() {
  const { register, handleSubmit, setError, formState } = useForm({
    resolver: zodResolver(schema),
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
      <p className="mt-5 text-sm">
        <Link to="/login" className="text-primary underline underline-offset-2">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  )
}
