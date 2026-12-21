import sample from '../samples/Fees.txt?raw'

export const SAMPLE = sample.trim().replace(/\r\n/g, '\n')
export type Key = 'due' | 'deadline' | 'reference' | 'annual' | 'paid'
export type Recipient = 'match' | 'mismatch'
export type Terms = 'standard' | 'expired' | 'missing'
export type Review = {
  ready: boolean
  fields: Partial<Record<Key, { value: string | number; line: number }>>
  lines: { text: string; index: number; label: string }[]
  issues: { message: string; lines: number[] }[]
  beneficiary: {
    matched: boolean
    institution: string
    directory_id: string
    bank_id: string
  }
}
export type Offer = {
  id: string
  debit: number | null
  net: number | null
  eta: string | null
  expiry: string | null
}
export type Result = {
  rows: (Offer & { eligible: boolean; reason: string })[]
  winner: Offer | null
  runner: string | null
  difference: number | null
}
export const inr = (value: number) => '₹' + value.toLocaleString('en-IN')
export const gbp = (value: number) => '£' + value.toLocaleString('en-GB')
export function formatDate(
  iso: string,
  options: Intl.DateTimeFormatOptions = {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  },
  hindi = false,
) {
  return new Intl.DateTimeFormat(hindi ? 'hi-IN' : 'en-GB', {
    ...options,
    timeZone: 'UTC',
  }).format(new Date(iso + 'T12:00:00Z'))
}
export async function request<T>(
  path: string,
  body: unknown,
  pdf = false,
): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api/' + path, {
      method: 'POST',
      headers: { 'Content-Type': pdf ? 'application/pdf' : 'application/json' },
      body: pdf ? (body as Blob) : JSON.stringify(body),
      signal: AbortSignal.timeout(20000),
    })
  } catch {
    throw new Error(
      'Disconnected preview. Start or reconnect the local Python service, then try again.',
    )
  }
  if (
    !response.headers.get('content-type')?.includes('application/json') ||
    response.status >= 500
  )
    throw new Error(
      'Disconnected preview. Start or reconnect the local Python service, then try again.',
    )
  const data = await response.json()
  if (!response.ok)
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'The request could not be completed.',
    )
  return data
}
