import { zodResolver } from '@hookform/resolvers/zod'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect } from '@/components/ui/input'
import { ApiError, errorMessage } from '@/lib/api'
import { PasswordLinkResult } from './password-link-result'
import { useAddEmployee, useRoles } from './use-employees'

const schema = z.object({
  full_name: z.string().trim().min(1, 'Enter a name.').max(200, 'Use at most 200 characters.'),
  email: z.email('Enter a valid email address.'),
  role_code: z.string().min(1, 'Choose a role.'),
})

export function AddEmployee({ companyId }: { companyId: string }) {
  const roles = useRoles()
  const add = useAddEmployee(companyId)
  const { register, handleSubmit, control, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { full_name: '', email: '', role_code: '' },
  })
  const { errors } = formState
  const roleCode = useWatch({ control, name: 'role_code' })
  const role = roles.data?.find(({ code }) => code === roleCode)

  if (add.data) {
    const { employee, password_link } = add.data
    return (
      <>
        <p role="status" className="mb-4 text-sm font-medium">
          {employee.full_name} was added as {employee.role_name}.
        </p>
        {password_link ? (
          <PasswordLinkResult email={employee.email} result={password_link} />
        ) : (
          <p className="text-sm text-muted-foreground">
            This person already has a BizLedger account and can sign in as usual.
          </p>
        )}
      </>
    )
  }

  const registered = add.error instanceof ApiError && add.error.code === 'registered_account'
  if (registered && add.variables) {
    const answer = (registered_account: 'keep' | 'replace') =>
      add.mutate({ ...add.variables, registered_account })
    return (
      <div className="space-y-4">
        <Notice tone="problem">{errorMessage(add.error)}</Notice>
        <div className="space-y-2">
          <Button className="w-full" onClick={() => answer('keep')}>
            It was them, give access
          </Button>
          <Button variant="outline" className="w-full" onClick={() => answer('replace')}>
            It was someone else, replace the account
          </Button>
        </div>
        <p className="text-sm text-muted-foreground">
          Replacing signs out whoever registered and gives you a password link for{' '}
          {add.variables.full_name}.
        </p>
      </div>
    )
  }

  return (
    <form
      onSubmit={handleSubmit((values) => add.mutate(values))}
      noValidate
      className="space-y-4"
    >
      {add.error && <Notice tone="problem">{errorMessage(add.error)}</Notice>}
      <Field label="Full name" error={errors.full_name?.message}>
        <Input autoComplete="off" {...register('full_name')} />
      </Field>
      <Field label="Email" error={errors.email?.message}>
        <Input type="email" autoComplete="off" {...register('email')} />
      </Field>
      <Field label="Role" hint={role?.description} error={errors.role_code?.message}>
        <NativeSelect {...register('role_code')}>
          <option value="">Choose a role</option>
          {roles.data?.map(({ code, name }) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <Button type="submit" disabled={add.isPending}>
        Add employee
      </Button>
    </form>
  )
}
