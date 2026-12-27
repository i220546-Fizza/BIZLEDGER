import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api'
import { upTo } from '@/lib/forms'
import { newId } from '@/lib/id'
import { useEmailDraft, useSendEmail, type DocumentRef, type EmailDraft } from './use-emails'

const schema = z.object({
  to: z
    .string()
    .transform((value) => value.split(/[,;\s]+/).filter(Boolean))
    .refine((list) => list.length > 0 && list.every((item) => z.email().safeParse(item).success), {
      message: 'Enter a valid email address. Separate several with commas.',
    })
    .refine((list) => list.length <= 5, { message: 'Use at most 5 addresses.' }),
  subject: upTo(200).min(1, 'Enter a subject.'),
  message: upTo(5000).min(1, 'Enter a message.'),
})

type Props = { companyId: string; document: DocumentRef; onClose: () => void }

export function EmailDialog(props: Props) {
  const { data, error } = useEmailDraft(props.companyId, props.document)
  return (
    <Dialog
      open
      onClose={props.onClose}
      title="Email to customer"
      description="The PDF is attached automatically."
    >
      {error && <Notice tone="problem">{errorMessage(error)}</Notice>}
      {!data && !error && <Skeleton className="h-64" role="status" aria-label="Loading" />}
      {data && !data.is_set_up && (
        <Notice>
          Email is not set up for this company yet. A Company Admin can do that under Settings.
        </Notice>
      )}
      {data?.is_set_up && <EmailForm {...props} draft={data} />}
    </Dialog>
  )
}

function EmailForm({ companyId, document, onClose, draft }: Props & { draft: EmailDraft }) {
  const send = useSendEmail(companyId)
  // One id for this form: pressing the button twice cannot send two emails.
  const [requestId] = useState(newId)
  const { register, handleSubmit, formState } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { to: draft.to, subject: draft.subject, message: draft.message },
  })
  const { errors } = formState
  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={handleSubmit((values) =>
        send.mutate(
          {
            ...values,
            request_id: requestId,
            document_type: document.type,
            document_id: document.id,
          },
          { onSuccess: onClose },
        ),
      )}
    >
      {send.error && <Notice tone="problem">{errorMessage(send.error)}</Notice>}
      <Field label="To" error={errors.to?.message}>
        <Input inputMode="email" autoComplete="off" {...register('to')} />
      </Field>
      <Field label="Subject" error={errors.subject?.message}>
        <Input {...register('subject')} />
      </Field>
      <Field label="Message" error={errors.message?.message}>
        <Textarea rows={8} {...register('message')} />
      </Field>
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>
          Go back
        </Button>
        <Button type="submit" disabled={send.isPending}>
          Send email
        </Button>
      </div>
    </form>
  )
}
