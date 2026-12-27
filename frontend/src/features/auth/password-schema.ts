import { z } from 'zod'

/** Mirrors the server's rule, which is the one that counts. */
export const newPassword = z
  .string()
  .min(10, 'Use at least 10 characters.')
  .max(128, 'Use at most 128 characters.')
