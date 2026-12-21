import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { Search, Plus, ArrowUpRight, FolderOpen } from 'lucide-react'
import { Card, Field, form, api, useData, useAction, Status } from './shared'
import { type User, type CaseRow, type University, money, day } from './types'
export function Dashboard({ user }: { user: User }) {
  const list = useData<CaseRow[]>('/cases'),
    [search, setSearch] = useState(''),
    action = useAction(),
    nav = useNavigate()
  return (
    <>
      <header className="work-heading">
        <div>
          <p>
            {user.role === 'parent' ? 'Family workspace' : 'Education payments'}
          </p>
          <h1>
            {user.role === 'parent'
              ? 'Shared payment cases'
              : 'Your payment cases'}
          </h1>
        </div>
        <FolderOpen size={32} />
      </header>
      <div className="workspace-grid">
        <Card title="Case directory">
          <label className="searchbox">
            <Search size={16} />
            <input
              aria-label="Search cases"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Find a case or university"
            />
          </label>
          <Status loading={list.isLoading} error={list.error} />
          {list.data?.length === 0 && (
            <p>
              {user.role === 'parent'
                ? 'Open a family invitation to see its case here.'
                : 'Create a case to review a tuition bill and collect quotes.'}
            </p>
          )}
          {list.data
            ?.filter((c) =>
              (c.title + (c.institution || ''))
                .toLowerCase()
                .includes(search.toLowerCase()),
            )
            .map((c) => (
              <Link
                className="case-link"
                key={c.id}
                to={
                  '/case/' +
                  c.id +
                  '/' +
                  (user.role === 'parent' ? 'family' : 'documents')
                }
              >
                <span>
                  <strong>{c.title}</strong>
                  <small>
                    {c.institution || 'Awaiting document review'} · Revision{' '}
                    {c.revision}
                  </small>
                </span>
                <ArrowUpRight size={17} />
              </Link>
            ))}
        </Card>
        {user.role === 'student' ? (
          <Card title="Create a payment case">
            <form
              className="work-form"
              onSubmit={(e) => {
                const f = form(e)
                void action.run(
                  () => api<{ id: string }>('/cases', 'POST', f),
                  (r) => nav('/case/' + r.id + '/documents'),
                )
              }}
            >
              <Field label="Case name" name="title" />
              <button className="primary" disabled={action.busy}>
                <Plus size={16} />
                Create case
              </button>
            </form>
            {action.feedback}
          </Card>
        ) : (
          <Card title="Account access">
            <p>
              Signed in as {user.name} · {user.role}
            </p>
            <Link
              to={
                user.role === 'admin'
                  ? '/admin'
                  : user.role === 'provider'
                    ? '/private'
                    : '/profile'
              }
            >
              Open{' '}
              {user.role === 'admin'
                ? 'administration'
                : user.role === 'provider'
                  ? 'private comparison'
                  : 'profile'}
            </Link>
          </Card>
        )}
      </div>
    </>
  )
}
export function Forex() {
  const [cc, setCc] = useState('GBP'),
    [amount, setAmount] = useState(''),
    q = useData<{
      source: string
      status: string
      observations: { day: string; rate: number; created: number }[]
    }>('/fx/' + cc)
  const data =
      q.data?.observations.map((p) => ({ ...p, rate: Number(p.rate) })) || [],
    latest = data.at(-1)
  return (
    <Card title="Reference exchange rates">
      <p>
        Daily reference observations for currency conversion. Executable bank
        quotes are entered in a payment case.
      </p>
      <div className="work-form two-cols">
        <label className="input-field">
          Foreign currency
          <select value={cc} onChange={(e) => setCc(e.target.value)}>
            {['GBP', 'USD', 'EUR', 'AUD', 'CAD', 'SGD', 'CHF', 'NZD'].map(
              (x) => (
                <option key={x}>{x}</option>
              ),
            )}
          </select>
        </label>
        <label className="input-field">
          Amount
          <input
            type="number"
            min="0"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </label>
      </div>
      <Status loading={q.isLoading} error={q.error} />
      {latest && (
        <>
          <h3>
            1 {cc} = ₹{latest.rate}
          </h3>
          <p>
            {q.data?.source} · Rate date {latest.day} · Retrieved{' '}
            {day(latest.created)} · {q.data?.status}
          </p>
          {amount && (
            <p>
              {Number(amount).toLocaleString('en-IN')} {cc} ≈{' '}
              {money(Math.round(Number(amount) * latest.rate * 100))}
            </p>
          )}
          <div className="chart" aria-label="Historical exchange-rate trend">
            <ResponsiveContainer width="100%" height={210}>
              <AreaChart data={data}>
                <CartesianGrid strokeDasharray="3 4" />
                <XAxis dataKey="day" tick={{ fontSize: 10 }} />
                <YAxis domain={['auto', 'auto']} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="rate"
                  stroke="#006c5e"
                  fill="#d4ece4"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
      <button className="outline" onClick={() => void q.refetch()}>
        Refresh rates
      </button>
    </Card>
  )
}
export function Settings({
  user,
  security = false,
}: {
  user: User
  security?: boolean
}) {
  const action = useAction(),
    sec = useData<{
      sessions: { id: string; created: number; expires: number }[]
      audit: { action: string; created: number }[]
    }>('/me/security', security),
    nav = useNavigate()
  return (
    <Card title={security ? 'Security and privacy' : 'Profile and settings'}>
      {action.feedback}
      {security ? (
        <>
          <h3>Active sessions</h3>
          {sec.data?.sessions.map((s) => (
            <div className="record" key={s.id}>
              Started {day(s.created)} · Expires {day(s.expires)}{' '}
              <button
                className="quiet"
                onClick={() =>
                  void action.run(() => api('/me/sessions/' + s.id, 'DELETE'))
                }
              >
                Revoke session
              </button>
            </div>
          ))}
          <h3>Account activity</h3>
          {sec.data?.audit.map((a, i) => (
            <p key={i}>
              {a.action} · {day(a.created)}
            </p>
          ))}
          <form
            className="work-form"
            onSubmit={(e) => {
              const f = form(e)
              if (
                confirm(
                  'Permanently delete your account, case documents and owned records?',
                )
              )
                void action.run(
                  () => api('/me', 'DELETE', f),
                  () => nav('/'),
                )
            }}
          >
            <Field
              label="Confirm password to delete account"
              name="password"
              type="password"
            />
            <button className="outline">Delete account</button>
          </form>
        </>
      ) : (
        <form
          className="work-form"
          onSubmit={(e) => {
            const f = form(e)
            void action.run(() => api('/me', 'PATCH', f))
          }}
        >
          <p>
            {user.email} · {user.role}
          </p>
          <Field label="Display name" name="name" initial={user.name} />
          <Field
            label="Explanation language"
            name="language"
            initial={user.language}
          >
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
          </Field>
          <button className="primary">Save profile</button>
          <Link to="/security">Manage security and privacy</Link>
        </form>
      )}
    </Card>
  )
}
export function Notifications() {
  const q =
      useData<
        { id: string; message: string; seen: boolean; created: number }[]
      >('/notifications'),
    a = useAction()
  return (
    <Card title="Notifications">
      <Status loading={q.isLoading} error={q.error} />
      {q.data?.length ? (
        q.data.map((n) => (
          <div className="record" key={n.id}>
            {n.seen ? 'Read' : 'New'} · {n.message}
            <small>{day(n.created)}</small>
          </div>
        ))
      ) : (
        <p>Your case updates will appear here.</p>
      )}
      <button
        className="outline"
        disabled={!q.data?.some((n) => !n.seen)}
        onClick={() => void a.run(() => api('/notifications/read', 'POST'))}
      >
        Mark all as read
      </button>
      {a.feedback}
    </Card>
  )
}
export function Payments() {
  const nav = useNavigate()
  const q =
      useData<
        {
          id: string
          case_id: string
          title: string
          state: string
          provider: string
          created: number
          events: { state: string; created: number }[]
        }[]
      >('/payments'),
    a = useAction()
  return (
    <Card title="Payment history and tracking">
      <p>
        Each request is tracked by the authorised provider. A redirect alone
        cannot confirm a payment.
      </p>
      <Status loading={q.isLoading} error={q.error} />
      {q.data?.length === 0 && <p>No provider sessions have been created.</p>}
      {q.data?.map((p) => (
        <div className="record" key={p.id}>
          <Link to={'/case/' + p.case_id + '/handoff'}>{p.title}</Link>
          <strong>
            {p.provider} · {p.state}
          </strong>
          <small>{day(p.created)}</small>
          {p.events.map((e) => (
            <p key={e.state}>
              {e.state} · {day(e.created)}
            </p>
          ))}
          {['failed', 'cancelled'].includes(p.state) && (
            <button
              className="outline"
              onClick={() =>
                void a.run(
                  () =>
                    api<{ case_id: string }>(
                      '/payments/' + p.id + '/retry',
                      'POST',
                    ),
                  (r) => nav('/case/' + r.case_id + '/family'),
                )
              }
            >
              Prepare retry
            </button>
          )}
          <form
            className="work-form"
            onSubmit={(e) => {
              const f = form(e)
              void a.run(() =>
                api('/payments/' + p.id + '/reconcile', 'POST', f),
              )
            }}
          >
            <Field label="Provider payment reference" name="tracking" />
            <button className="outline">Reconcile with provider</button>
          </form>
          {['failed', 'initiated'].includes(p.state) && (
            <button
              className="quiet"
              onClick={() => {
                if (confirm('Request sandbox cancellation from the provider?'))
                  void a.run(() =>
                    api('/payments/' + p.id + '/cancel', 'POST', {
                      tracking: '',
                    }),
                  )
              }}
            >
              Request cancellation
            </button>
          )}
        </div>
      ))}
      {a.feedback}
    </Card>
  )
}
export function Reports() {
  const q = useData<CaseRow[]>('/cases')
  return (
    <Card title="Reports and analytics">
      <Status loading={q.isLoading} error={q.error} />
      <p>
        {q.data?.length ?? 0} accessible cases ·{' '}
        {q.data?.filter((c) => c.amount != null).length ?? 0} with reviewed
        amounts
      </p>
      {q.data?.map((c) => (
        <div className="record" key={c.id}>
          <strong>{c.title}</strong>
          <p>{money(c.amount, c.currency || 'GBP')}</p>
          <a href={'/api/v1/cases/' + c.id + '/report.pdf'}>
            Download family report
          </a>
        </div>
      ))}
    </Card>
  )
}
export function Admin() {
  const q = useData<{
      counts: Record<string, number>
      events: { action: string; created: number }[]
    }>('/admin'),
    directory = useData<University[]>('/universities'),
    a = useAction()
  return (
    <>
      <Card title="Administrator dashboard">
        <Status loading={q.isLoading} error={q.error} />
        <div className="admin-metrics">
          {Object.entries(q.data?.counts || {}).map(([k, v]) => (
            <p key={k}>
              <strong>{v}</strong>
              {k}
            </p>
          ))}
        </div>
      </Card>
      <Card title="Independently reviewed university directory">
        <p>
          Register an identifier after checking the university’s official
          payment instructions through an independent channel.
        </p>
        <form
          className="work-form two-cols"
          onSubmit={(e) => {
            const f = form(e)
            void a.run(() =>
              api('/admin/universities', 'POST', {
                ...f,
                providers: f.providers
                  .split(',')
                  .map((x) => x.trim())
                  .filter(Boolean),
              }),
            )
          }}
        >
          {['name', 'country', 'beneficiary', 'source', 'providers'].map(
            (k, i) => (
              <Field
                key={k}
                label={
                  [
                    'University name',
                    'Country',
                    'Reviewed beneficiary identifier',
                    'Official verification source (HTTPS)',
                    'Allowed providers (comma-separated, optional)',
                  ][i]
                }
                name={k}
                required={k !== 'providers'}
              />
            ),
          )}
          <label className="check">
            <input type="checkbox" required />I independently checked this
            source.
          </label>
          <button className="primary">Register verified directory entry</button>
        </form>
        {a.feedback}
        {directory.data?.map((u) => (
          <p key={u.id}>
            {u.name} · {u.country} · {u.id}
          </p>
        ))}
      </Card>
    </>
  )
}
