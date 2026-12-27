import { z } from 'zod'

/** Trimmed text with a length limit that matches the server's. */
export const upTo = (length: number) =>
  z.string().trim().max(length, `Use at most ${length} characters.`)

export const optionalEmail = z
  .string()
  .trim()
  .refine((value) => value === '' || z.email().safeParse(value).success, {
    message: 'Enter a valid email address.',
  })

/**
 * Only the values the user changed. Sending nothing else means two people editing
 * the same record do not undo each other.
 */
export function onlyChanged<T extends Record<string, unknown>>(
  values: T,
  dirtyFields: Partial<Record<keyof T, unknown>>,
): Partial<T> {
  return Object.fromEntries(
    Object.entries(values).filter(([name]) => dirtyFields[name as keyof T]),
  ) as Partial<T>
}
