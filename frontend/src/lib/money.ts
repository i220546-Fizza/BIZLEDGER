/**
 * Money arrives from the server as text and is only formatted here, never turned
 * into a number: JavaScript numbers cannot hold every amount exactly.
 */
export function formatMoney(amount: string): string {
  const [whole, fraction = ''] = amount.split('.')
  return `${whole.replace(/\B(?=(\d{3})+$)/g, ',')}.${fraction.padEnd(2, '0')}`
}
