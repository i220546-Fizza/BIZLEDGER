import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { useUser } from '@/features/auth/auth-context'
import { RecoveryCodeSection } from '@/features/auth/recovery-code-section'
import { newPassword } from '@/features/auth/password-schema'
import { apiVoid, errorMessage } from '@/lib/api'

const schema = z
  .object({
    current: z.string().min(1, 'Enter your current password.'),
    password: newPassword,
    repeat: z.string(),
  })
  .refine((data) => data.password === data.repeat, {
    path: ['repeat'],
    message: 'The passwords do not match.',
  })

export function AccountPage() {
  const user = useUser()
  const { register, handleSubmit, setError, reset, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { current: '', password: '', repeat: '' },
  })
  const { errors, isSubmitting, isSubmitSuccessful } = formState

  const submit = handleSubmit(async ({ current, password }) => {
    try {
      await apiVoid('/auth/change-password', {
        method: 'POST',
        body: { current_password: current, new_password: password },
      })
      reset(undefined, { keepIsSubmitSuccessful: true })
    } catch (error) {
      setError('root', { message: errorMessage(error) })
    }
  })

  return (
    <>
      <PageHeader title="Your account" description={`${user.full_name}, ${user.email}`} />
      <div className="space-y-6">
        <section aria-labelledby="change-password" className="max-w-md rounded-lg border p-5">
          <h2 id="change-password" className="mb-4 text-sm font-semibold">
            Change password
          </h2>
          {errors.root && <Notice tone="problem">{errors.root.message}</Notice>}
          {isSubmitSuccessful && !errors.root && (
            <Notice tone="success">
              Your password is changed. Any other devices have been signed out.
            </Notice>
          )}
          <form onSubmit={submit} noValidate className="space-y-4">
            <Field label="Current password" error={errors.current?.message}>
              <Input type="password" autoComplete="current-password" {...register('current')} />
            </Field>
            <Field
              label="New password"
              hint="At least 10 characters."
              error={errors.password?.message}
            >
              <Input type="password" autoComplete="new-password" {...register('password')} />
            </Field>
            <Field label="Repeat the new password" error={errors.repeat?.message}>
              <Input type="password" autoComplete="new-password" {...register('repeat')} />
            </Field>
            <Button type="submit" disabled={isSubmitting}>
              Change password
            </Button>
          </form>
        </section>
        <RecoveryCodeSection />
      </div>
    </>
  )
}
