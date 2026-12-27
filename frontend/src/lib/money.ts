/**
 * Money arrives from the server as text and is only formatted here, never turned
 * into a number: JavaScript numbers cannot hold every amount exactly.
 */
export function formatMoney(amount: string): string {
  const [whole, fraction = ''] = amount.split('.')
  return `${whole.replace(/\B(?=(\d{3})+$)/g, ',')}.${fraction.padEnd(2, '0')}`
}

/** "10.000" as "10" and "1500.500" as "1,500.5". */
export function formatQuantity(quantity: string): string {
  const [whole, fraction = ''] = quantity.split('.')
  const decimals = fraction.replace(/0+$/, '')
  return whole.replace(/\B(?=(\d{3})+$)/g, ',') + (decimals && `.${decimals}`)
}

/**
 * Exact sums, for typed amounts only: how much of a payment is still to be applied.
 * Totals of documents always come from the server.
 */
export function toCents(amount: string): bigint {
  const [whole, fraction = ''] = amount.split('.')
  return BigInt(whole + fraction.padEnd(2, '0'))
}

export function fromCents(cents: bigint): string {
  const digits = String(cents < 0n ? -cents : cents).padStart(3, '0')
  return `${cents < 0n ? '-' : ''}${digits.slice(0, -2)}.${digits.slice(-2)}`
}

/** Whether an amount sent by the server is zero. */
export const isZero = (amount: string) => /^-?0*\.?0*$/.test(amount)
