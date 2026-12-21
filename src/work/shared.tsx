import { useState, type ReactNode, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
export async function api<T>(
  path: string,
  method = 'GET',
  data?: unknown,
  media = 'application/json',
): Promise<T> {
  const r = await fetch('/api/v1' + path, {
    method,
    headers: { 'X-FeeRoute': 'workspace', 'Content-Type': media },
    body:
      data === undefined
        ? undefined
        : media === 'application/json'
          ? JSON.stringify(data)
          : (data as BodyInit),
    cache: 'no-store',
  })
  if (!r.ok) {
    const p = await r.json().catch(() => ({}))
    throw new Error(p.detail || 'The service is unavailable. Please try again.')
  }
  return r.json()
}
export function useData<T>(path: string, enabled = true) {
  const query = useQuery({
    queryKey: [path],
    queryFn: () => api<T>(path),
    enabled,
    retry: false,
  })
  return { ...query, data: query.isError ? undefined : query.data }
}
export function useAction() {
  const client = useQueryClient(),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState(''),
    [error, setError] = useState(false)
  async function run<T>(work: () => Promise<T>, done?: (v: T) => void) {
    setBusy(true)
    setMessage('')
    setError(false)
    try {
      const res = await work()
      await client.invalidateQueries()
      done?.(res)
      if (res && typeof res === 'object' && 'message' in res)
        setMessage(String(res.message))
    } catch (e) {
      setError(true)
      setMessage(e instanceof Error ? e.message : 'Request failed.')
    } finally {
      setBusy(false)
    }
  }
  return {
    run,
    busy,
    feedback: message ? (
      <p
        className={error ? 'alert' : 'saved'}
        role={error ? 'alert' : 'status'}
      >
        {message}
      </p>
    ) : busy ? (
      <p className="muted small" role="status">
        <LoaderCircle size={14} className="inline spin" /> Working…
      </p>
    ) : null,
  }
}
export function Field({
  label,
  name,
  type = 'text',
  initial = '',
  required = true,
  children,
}: {
  label: string
  name: string
  type?: string
  initial?: string | number | null
  required?: boolean
  children?: ReactNode
}) {
  const attrs = { name, defaultValue: initial ?? '', required }
  return (
    <label className="input-field">
      <span>{label}</span>
      {children ? (
        <select {...attrs}>{children}</select>
      ) : type === 'textarea' ? (
        <textarea {...attrs} rows={4} />
      ) : (
        <input
          {...attrs}
          type={type}
          step={type === 'number' ? 'any' : undefined}
          min={type === 'number' ? 0 : undefined}
          autoComplete={
            name === 'password'
              ? 'current-password'
              : name === 'email'
                ? 'email'
                : undefined
          }
        />
      )}
    </label>
  )
}
export function form(e: FormEvent<HTMLFormElement>) {
  e.preventDefault()
  return Object.fromEntries(new FormData(e.currentTarget)) as Record<
    string,
    string
  >
}
export function Card({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  return (
    <section className="panel work-card">
      <h2>{title}</h2>
      {children}
    </section>
  )
}
export function Status({
  loading,
  error,
}: {
  loading: boolean
  error: Error | null
}) {
  return error ? (
    <div role="alert" className="alert">
      {error.message}
    </div>
  ) : loading ? (
    <div role="status" className="skeleton">
      Loading workspace…
    </div>
  ) : null
}
export function Navigation({
  paths,
}: {
  paths: { to: string; label: string }[]
}) {
  return (
    <div className="work-tabs">
      {paths.map((p) => (
        <a key={p.to} href={'#' + p.to}>
          {p.label}
        </a>
      ))}
    </div>
  )
}
