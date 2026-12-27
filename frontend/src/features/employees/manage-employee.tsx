import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { NativeSelect } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'
import { PasswordLinkResult } from './password-link-result'
import {
  useCreatePasswordLink,
  useRoles,
  useUpdateEmployee,
  type Employee,
} from './use-employees'

export function ManageEmployee({
  companyId,
  employee,
  onDone,
}: {
  companyId: string
  employee: Employee
  onDone: () => void
}) {
  const roles = useRoles()
  const update = useUpdateEmployee(companyId, employee.id)
  const link = useCreatePasswordLink(companyId, employee.id)
  const [roleCode, setRoleCode] = useState(employee.role_code)
  const problem = update.error ?? link.error

  if (link.data) return <PasswordLinkResult email={employee.email} result={link.data} />

  return (
    <div className="space-y-6">
      {problem && <Notice tone="problem">{errorMessage(problem)}</Notice>}
      <div className="space-y-3">
        <Field
          label="Role"
          hint={roles.data?.find(({ code }) => code === roleCode)?.description}
        >
          <NativeSelect value={roleCode} onChange={(event) => setRoleCode(event.target.value)}>
            {roles.data?.map(({ code, name }) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Button
          disabled={roleCode === employee.role_code || update.isPending}
          onClick={() => update.mutate({ role_code: roleCode }, { onSuccess: onDone })}
        >
          Save role
        </Button>
      </div>
      <div className="space-y-2 border-t pt-5">
        <h3 className="text-sm font-medium">Password</h3>
        <p className="text-sm text-muted-foreground">
          Create a one-time link for setting a new password. Earlier links stop working.
        </p>
        <Button variant="outline" disabled={link.isPending} onClick={() => link.mutate()}>
          Create password link
        </Button>
      </div>
      <div className="space-y-2 border-t pt-5">
        <h3 className="text-sm font-medium">Access to this company</h3>
        <p className="text-sm text-muted-foreground">
          {employee.is_active
            ? 'Deactivating takes effect at once. Their access to other companies does not change.'
            : 'This person cannot open this company at the moment.'}
        </p>
        <Button
          variant="outline"
          disabled={update.isPending}
          onClick={() => update.mutate({ is_active: !employee.is_active }, { onSuccess: onDone })}
        >
          {employee.is_active ? 'Deactivate access' : 'Activate access'}
        </Button>
      </div>
    </div>
  )
}
