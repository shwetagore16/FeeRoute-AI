export type User = {
  id: string
  name: string
  email: string
  role: 'student' | 'parent' | 'provider' | 'admin'
  language: 'en' | 'hi'
}
export type University = {
  id: string
  name: string
  country: string
  source: string
  beneficiary: string
  providers: string[]
}
export type Quote = {
  id: string
  provider: string
  net: number | null
  debit: number | null
  rate: string | null
  currency: string
  eta: string | null
  expiry: string | null
  beneficiary: string
  charges: Record<string, number>
}
export type Analysis = {
  text: string
  kind: string
  fields: { id: string; label: string; value: string; line: number }[]
  issues: string[]
}
export type Decision = {
  winner: string | null
  savings: number | null
  rows: {
    id: string
    provider: string
    debit: number | null
    reasons: string[]
    extra_charges_paise?: number | null
  }[]
}
export type CaseRow = {
  id: string
  title: string
  institution: string | null
  amount: number | null
  currency: string | null
  revision: number
  created: number
}
export type CaseFile = CaseRow & {
  owner: string
  reference: string | null
  university_id: string | null
  beneficiary: string | null
  deadline: string | null
  reviewed: boolean
  offers: Quote[]
  documents: { id: string; kind: string; created: number }[]
  shares: { id: string; email: string; revoked: boolean; expires: number }[]
  approvals: { decision: string; note: string }[]
  payments: { id: string; state: string }[]
  recommendation: {
    id: string
    offer_id: string | null
    detail: Decision
  } | null
}
export function money(n: number | null, c = 'INR') {
  return n == null
    ? 'Awaiting terms'
    : Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: c,
        maximumFractionDigits: 2,
      }).format(n / 100)
}
export const day = (n: number) => new Date(n * 1000).toLocaleString()
export type Integration = {
  flywire: string
  live_processing: boolean
  contract: string | null
  chain: number
  rpc_configured: boolean
}
