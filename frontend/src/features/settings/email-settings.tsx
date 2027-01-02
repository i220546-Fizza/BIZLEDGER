import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { Input, NativeSelect } from '@/components/ui/input'
import { ConfirmDialog } from '@/features/documents/confirm-dialog'
import {
  useEmailSettings,
  useRemoveEmailSettings,
  useSaveEmailSettings,
  useTestEmail,
  type EmailSettings as Settings,
} from '@/features/emails/use-emails'
import { errorMessage } from '@/lib/api'
import { upTo } from '@/lib/forms'
import { SettingsSection } from './settings-section'

const schema = z.object({
  host: upTo(255).regex(/^[^\s/:@]+$/, "Enter only the server's name, such as smtp.example.com."),
  port: z.string().regex(/^[1-9]\d{0,4}$/, 'Enter a port number.'),
  security: z.enum(['starttls', 'ssl', 'none']),
  username: upTo(320),
  password: z.string().max(500),
  from_name: upTo(200).min(1, 'Enter the name customers see.'),
  from_address: z.string().trim().pipe(z.email('Enter a valid email address.')),
})
type Values = z.input<typeof schema>

const valuesOf = (settings: Settings | null, companyName: string): Values => ({
  host: settings?.host ?? '',
  port: String(settings?.port ?? 587),
  security: settings?.security ?? 'starttls',
  username: settings?.username ?? '',
  password: '',
  from_name: settings?.from_name ?? companyName,
  from_address: settings?.from_address ?? '',
})

export function EmailSettings({
  companyId,
  companyName,
}: {
  companyId: string
  companyName: string
}) {
  const { data, error } = useEmailSettings(companyId)
  return (
    <SettingsSection
      title="Email"
      description="The mailbox this company sends invoices, cash memos, quotations and receipts from. Your email provider gives you these details."
    >
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {data && !data.can_save_password && (
        <Notice tone="problem">
          The server has no ENCRYPTION_KEY yet, so a password cannot be saved. The README says how to
          set it.
        </Notice>
      )}
      {data && (
        <EmailForm
          key={JSON.stringify(data.settings)}
          companyId={companyId}
          companyName={companyName}
          settings={data.settings}
        />
      )}
    </SettingsSection>
  )
}

function EmailForm({
  companyId,
  companyName,
  settings,
}: {
  companyId: string
  companyName: string
  settings: Settings | null
}) {
  const save = useSaveEmailSettings(companyId)
  const { register, control, handleSubmit, formState, reset } = useForm({
    resolver: zodResolver(schema),
    defaultValues: valuesOf(settings, companyName),
  })
  const { errors, isDirty } = formState
  const security = useWatch({ control, name: 'security' })

  const submit = handleSubmit((values) =>
    save.mutate(
      {
        ...values,
        port: Number(values.port),
        username: values.username || null,
        // Left blank, the saved password stays.
        password: values.password || null,
      },
      { onSuccess: (saved) => reset(valuesOf(saved.settings, companyName)) },
    ),
  )
  return (
    <>
      {save.error && <Notice tone="problem">{errorMessage(save.error)}</Notice>}
      <form onSubmit={submit} noValidate autoComplete="off">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Mail server" error={errors.host?.message}>
            <Input placeholder="smtp.example.com" {...register('host')} />
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Port" error={errors.port?.message}>
              <Input inputMode="numeric" {...register('port')} />
            </Field>
            <Field label="Security">
              <NativeSelect {...register('security')}>
                <option value="starttls">STARTTLS</option>
                <option value="ssl">SSL/TLS</option>
                <option value="none">None</option>
              </NativeSelect>
            </Field>
          </div>
          <Field
            label="Username"
            hint={security === 'none' ? 'Needs STARTTLS or SSL/TLS.' : 'Often the full email address.'}
            error={errors.username?.message}
          >
            <Input autoComplete="off" {...register('username')} />
          </Field>
          <Field
            label="Password"
            hint={
              settings?.has_password
                ? 'Saved. Leave blank to keep it.'
                : 'Stored encrypted. Some providers need an app password.'
            }
            error={errors.password?.message}
          >
            <Input type="password" autoComplete="new-password" {...register('password')} />
          </Field>
          <Field label="Sender name" error={errors.from_name?.message}>
            <Input {...register('from_name')} />
          </Field>
          <Field label="Sender address" error={errors.from_address?.message}>
            <Input type="email" {...register('from_address')} />
          </Field>
        </div>
        <Button type="submit" className="mt-5" disabled={!isDirty || save.isPending}>
          Save email settings
        </Button>
      </form>
      {settings && <SavedSettings companyId={companyId} isDirty={isDirty} />}
    </>
  )
}

/** Try or remove what is saved. */
function SavedSettings({ companyId, isDirty }: { companyId: string; isDirty: boolean }) {
  const test = useTestEmail(companyId)
  const remove = useRemoveEmailSettings(companyId)
  const [removing, setRemoving] = useState(false)
  return (
    <div className="mt-6 border-t pt-5">
      {test.error && <Notice tone="problem">{errorMessage(test.error)}</Notice>}
      {test.data?.ok && <Notice tone="success">Test email sent to {test.data.sent_to}.</Notice>}
      {test.data?.error && <Notice tone="problem">{test.data.error}</Notice>}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          disabled={isDirty || test.isPending}
          onClick={() => test.mutate()}
        >
          {test.isPending ? 'Sending…' : 'Send a test to my address'}
        </Button>
        <Button variant="ghost" onClick={() => setRemoving(true)}>
          Remove email settings
        </Button>
      </div>
      {removing && (
        <ConfirmDialog
          title="Remove these email settings?"
          description="The saved password is deleted, and this company cannot send emails until new settings are saved."
          confirm="Remove"
          error={remove.error ? errorMessage(remove.error) : undefined}
          busy={remove.isPending}
          onClose={() => setRemoving(false)}
          onConfirm={() => remove.mutate()}
        />
      )}
    </div>
  )
}
