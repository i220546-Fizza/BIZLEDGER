import { useState } from 'react'
import { Notice } from '@/components/notice'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Field } from '@/components/ui/field'
import { Textarea } from '@/components/ui/input'

/** Confirms a step, and asks for a reason when one is needed. */
export function ConfirmDialog({
  title,
  description,
  confirm,
  asksReason,
  error,
  busy,
  onClose,
  onConfirm,
}: {
  title: string
  description: string
  confirm: string
  asksReason?: boolean
  error?: string
  busy: boolean
  onClose: () => void
  onConfirm: (reason: string) => void
}) {
  const [reason, setReason] = useState('')
  return (
    <Dialog open onClose={onClose} title={title} description={description}>
      {error && <Notice tone="problem">{error}</Notice>}
      <form
        onSubmit={(event) => {
          event.preventDefault()
          onConfirm(reason.trim())
        }}
      >
        {asksReason && (
          <Field label="Reason" className="mb-5">
            <Textarea
              maxLength={500}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
          </Field>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Go back
          </Button>
          <Button type="submit" disabled={busy || (asksReason && !reason.trim())}>
            {confirm}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
