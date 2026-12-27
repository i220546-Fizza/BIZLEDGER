import { decimalText } from '@/lib/forms'
import { fromCents, toCents } from '@/lib/money'
import type { Allocation } from './use-payments'

export const moneyText = decimalText(2, 'Enter an amount.')

/** An invoice a payment can go to. */
export type Target = {
  id: string
  number: string
  detail: string
  /** The most this payment can settle. */
  available: string
}
/** Typed amounts by invoice id. */
export type Shares = Record<string, string>

const cents = (text: string) => {
  const parsed = moneyText.safeParse(text)
  return parsed.success ? toCents(parsed.data) : null
}

/** Use the amount for the targets in the order given, until it runs out. */
export function fill(targets: Target[], amount: string): Shares {
  let left = cents(amount) ?? 0n
  const shares: Shares = {}
  for (const { id, available } of targets) {
    const most = toCents(available)
    const share = left < most ? left : most
    if (share > 0n) shares[id] = fromCents(share)
    left -= share
  }
  return shares
}

/** Checks typed shares, and says what is left of the payment. */
export function check(targets: Target[], amount: string, shares: Shares) {
  const errors: Record<string, string> = {}
  const allocations: Allocation[] = []
  let applied = 0n
  for (const { id, available } of targets) {
    const typed = shares[id]?.trim() ?? ''
    if (!typed) continue
    const share = cents(typed)
    if (share === null) errors[id] = 'Enter an amount.'
    else if (share > toCents(available)) errors[id] = 'More than is left to pay.'
    else if (share > 0n) {
      applied += share
      allocations.push({ invoice_id: id, amount: fromCents(share) })
    }
  }
  const left = (cents(amount) ?? 0n) - applied
  return {
    errors,
    allocations,
    applied: fromCents(applied),
    left: fromCents(left),
    isValid: Object.keys(errors).length === 0 && left >= 0n,
  }
}
