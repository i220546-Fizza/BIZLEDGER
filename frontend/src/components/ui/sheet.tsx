import { XIcon } from 'lucide-react'
import { Dialog as Primitive } from 'radix-ui'
import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

export const Sheet = Primitive.Root
export const SheetTrigger = Primitive.Trigger
export const SheetTitle = Primitive.Title

/** A panel that slides over the page from the left. */
export function SheetContent({
  className,
  children,
  ...props
}: ComponentProps<typeof Primitive.Content>) {
  return (
    <Primitive.Portal>
      <Primitive.Overlay className="fixed inset-0 z-50 bg-black/40" />
      <Primitive.Content
        className={cn('fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] shadow-lg', className)}
        {...props}
      >
        {children}
        <Primitive.Close className="absolute top-4 right-3 rounded-sm p-1.5 outline-none focus-visible:ring-2 focus-visible:ring-current">
          <XIcon className="size-5" />
          <span className="sr-only">Close</span>
        </Primitive.Close>
      </Primitive.Content>
    </Primitive.Portal>
  )
}
