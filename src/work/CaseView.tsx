import { useState } from 'react'
import { Link, useParams, useNavigate } from 'react-router-dom'
import { FileUp, ArrowRight, Download } from 'lucide-react'
import { api, Card, Field, form, Status, useAction, useData } from './shared'
import {
  money,
  day,
  type Analysis,
  type CaseFile,
  type User,
  type University,
  type Integration,
} from './types'
const currencies = [
  'GBP',
  'EUR',
  'USD',
  'CAD',
  'AUD',
  'NZD',
  'INR',
  'SGD',
  'CHF',
]
const chargeKeys = ['transfer', 'processing', 'intermediary', 'tax']
export function CaseView({ user }: { user: User }) {
  const { id, section = 'documents' } = useParams(),
    navigate = useNavigate(),
    path = '/cases/' + id,
    caseQ = useData<CaseFile>(path),
    unis = useData<University[]>('/universities')
  const [docId, setDoc] = useState(''),
    [fieldId, setFieldId] = useState(''),
    [line, setLine] = useState(-1),
    [consent, setConsent] = useState(false),
    [shareUrl, setShareUrl] = useState(''),
    [hindi, setHindi] = useState(user.language === 'hi')
  const c = caseQ.data,
    owner = c?.owner === user.id,
    docs = c?.documents || [],
    selected = docs.some((d) => d.id === docId) ? docId : docs.at(-1)?.id || ''
  const doc = useData<Analysis>(
      path + '/documents/' + selected,
      !!selected && owner,
    ),
    config = useData<Integration>('/integrations', section === 'handoff'),
    action = useAction()
  if (!c) return <Status loading={caseQ.isLoading} error={caseQ.error} />
  const editableField = doc.data?.fields.find(
    (f) => f.id === fieldId && f.line === line,
  )
  const candidates = (label: string) =>
    Array.from(
      new Set(
        doc.data?.fields
          .filter((field) => field.label === label)
          .map((field) => field.value) || [],
      ),
    )
  const value = (label: string) => {
    const values = candidates(label)
    return values.length === 1 ? values[0] : ''
  }
  const billValue = (label: string, saved: string | number | null) => {
    if (c.reviewed || doc.data?.kind === 'bank quotation') return saved ?? ''
    const values = candidates(label)
    if (values.length > 1) return ''
    return values[0] ?? saved ?? ''
  }
  const jump = (s: string) => navigate('/case/' + id + '/' + s),
    rec = c.recommendation,
    w = c.offers.find((o) => o.id === rec?.offer_id)
  const tabs = owner
    ? [
        'documents',
        'analysis',
        'university',
        'quotes',
        'recommendations',
        'family',
        'handoff',
        'report',
      ]
    : ['university', 'recommendations', 'family', 'report']
  async function upload(body: Blob | string, media: string) {
    await action.run(
      () =>
        api<{ id: string }>(
          path + '/documents?revision=' + c!.revision + '&consent=' + consent,
          'POST',
          body,
          media,
        ),
      (d) => {
        setDoc(d.id)
        jump('analysis')
      },
    )
  }
  return (
    <>
      <header className="work-heading">
        <div>
          <Link className="back-link" to="/dashboard">
            ← My cases
          </Link>
          <h1>{c.title}</h1>
          <p>
            {c.institution || 'Institution awaiting review'} · Revision{' '}
            {c.revision}
          </p>
        </div>
        <a className="outline" href={'/api/v1' + path + '/report.pdf'}>
          <Download size={15} />
          PDF report
        </a>
      </header>
      <nav className="work-tabs">
        {tabs.map((t) => (
          <Link
            className={section === t ? 'active' : ''}
            to={'/case/' + id + '/' + t}
            key={t}
          >
            {t}
          </Link>
        ))}
      </nav>
      {action.feedback}
      {section === 'documents' && owner && (
        <Card title="Upload fee documents">
          <p>
            PDF, JPG, PNG or plain text · up to 5 MiB. Scans use local English
            OCR.
          </p>
          <label className="check">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
            />
            I consent to storing and processing this document in my case.
          </label>
          <label className="upload-zone">
            <FileUp />
            <strong>Choose document</strong>
            <input
              aria-label="Choose document"
              disabled={!consent || action.busy}
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,.txt"
              onChange={(e) => {
                const f = e.target.files?.[0]
                e.target.value = ''
                if (f) void upload(f, f.type || 'text/plain')
              }}
            />
          </label>
          <form
            className="work-form"
            onSubmit={(e) => {
              const f = form(e)
              void upload(f.text, 'text/plain')
            }}
          >
            <Field
              label="Or paste the letter or bank quote"
              name="text"
              type="textarea"
            />
            <button className="primary" disabled={!consent || action.busy}>
              Analyse document
              <ArrowRight size={15} />
            </button>
          </form>
          <ul className="records">
            {docs.map((d) => (
              <li key={d.id}>
                <button
                  className="quiet"
                  onClick={() => {
                    setDoc(d.id)
                    jump('analysis')
                  }}
                >
                  {d.kind} · {day(d.created)}
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {section === 'analysis' && owner && (
        <div className="workspace-grid">
          <Card title="Source evidence">
            {docs.length > 0 && (
              <select
                aria-label="Stored document"
                value={selected}
                onChange={(e) => {
                  setDoc(e.target.value)
                  setLine(-1)
                }}
              >
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.kind} · {day(d.created)}
                  </option>
                ))}
              </select>
            )}
            <Status loading={doc.isLoading} error={doc.error} />
            {doc.data ? (
              <>
                <p>{doc.data.kind}</p>
                <ol className="evidence">
                  {doc.data.text.split('\n').map((s, i) => (
                    <li key={i} className={line === i ? 'highlight' : ''}>
                      <span>{i + 1}</span>
                      {s}
                    </li>
                  ))}
                </ol>
              </>
            ) : (
              <p>Upload a document to inspect its source lines.</p>
            )}
          </Card>
          <Card title="Extracted fields">
            {doc.data?.issues.map((issue) => (
              <p className="review-note" key={issue}>
                {issue}
              </p>
            ))}
            <div className="field-list">
              {doc.data?.fields
                .filter((f) => !f.label.endsWith('_currency'))
                .map((f, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      setLine(f.line)
                      setFieldId(f.id)
                    }}
                  >
                    <span>{f.label}</span>
                    <strong>{f.value}</strong>
                  </button>
                ))}
            </div>
            {editableField && (
              <form
                key={
                  selected +
                  '-' +
                  editableField.line +
                  '-' +
                  editableField.label
                }
                className="work-form"
                onSubmit={(e) => {
                  const f = form(e)
                  void action.run(() =>
                    api(path + '/documents/' + selected + '/field', 'PATCH', {
                      revision: c.revision,
                      field_id: editableField.id,
                      line: editableField.line,
                      label: editableField.label,
                      value: f.value,
                    }),
                  )
                }}
              >
                <Field
                  label={'Correct ' + editableField.label}
                  name="value"
                  initial={editableField.value}
                />
                <button className="outline" disabled={action.busy}>
                  Save correction
                </button>
              </form>
            )}
            <button
              className="primary"
              onClick={() =>
                jump(
                  doc.data?.kind === 'bank quotation' ? 'quotes' : 'university',
                )
              }
            >
              Review and correct fields
            </button>
            {selected && (
              <button
                className="quiet"
                disabled={action.busy}
                onClick={() => {
                  if (
                    confirm(
                      'Delete this document and invalidate the reviewed bill?',
                    )
                  )
                    void action.run(
                      () =>
                        api(
                          path +
                            '/documents/' +
                            selected +
                            '?revision=' +
                            c.revision,
                          'DELETE',
                        ),
                      () => {
                        setDoc('')
                        setLine(-1)
                        jump('documents')
                      },
                    )
                }}
              >
                Delete document
              </button>
            )}
          </Card>
        </div>
      )}
      {section === 'university' && (
        <Card
          title={owner ? 'Review university and bill' : 'Reviewed tuition bill'}
        >
          {owner ? (
            <form
              key={selected + '-' + (doc.data?.kind || '') + '-' + c.revision}
              className="work-form two-cols"
              onSubmit={(e) => {
                const f = form(e)
                void action.run(
                  () =>
                    api(path + '/facts', 'PUT', {
                      ...f,
                      revision: c.revision,
                      university_id: f.university_id || null,
                      confirmed: f.confirmed === 'on',
                    }),
                  () => jump('quotes'),
                )
              }}
            >
              <Field
                label="University"
                name="institution"
                initial={billValue('institution', c.institution)}
              />
              <Field
                label="Reviewed directory record"
                name="university_id"
                initial={c.university_id}
                required={false}
              >
                <option value="">Awaiting independent review</option>
                {unis.data?.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name} · {u.country}
                  </option>
                ))}
              </Field>
              <Field
                label="Billing currency"
                name="currency"
                initial={billValue('currency', c.currency)}
              >
                <option value="">Confirm currency</option>
                {currencies.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </Field>
              <Field
                label="Current instalment"
                name="amount"
                type="number"
                initial={billValue(
                  'due',
                  c.amount == null ? null : c.amount / 100,
                )}
              />
              <Field
                label="Receipt deadline"
                name="deadline"
                type="date"
                initial={billValue('deadline', c.deadline)}
              />
              <Field
                label="Payment reference"
                name="reference"
                initial={billValue('reference', c.reference)}
              />
              <Field
                label="Beneficiary identifier"
                name="beneficiary"
                initial={billValue('beneficiary', c.beneficiary)}
              />
              <label className="check">
                <input type="checkbox" required name="confirmed" />I reviewed
                the source, resolved conflicts and selected the current
                instalment.
              </label>
              <button className="primary" disabled={action.busy}>
                Save reviewed bill
              </button>
            </form>
          ) : (
            <p>
              {c.institution} · {money(c.amount, c.currency || 'GBP')} · Due{' '}
              {c.deadline} · Reference {c.reference}
            </p>
          )}
          {unis.data
            ?.filter((u) => u.id === c.university_id)
            .map((u) => (
              <p key={u.id}>
                Staff-reviewed directory · {u.beneficiary} ·{' '}
                <a href={u.source} target="_blank" rel="noreferrer">
                  Verification source
                </a>
              </p>
            ))}
        </Card>
      )}
      {section === 'quotes' && owner && (
        <Card title="Bank quotation management">
          <p>
            Enter the provider’s complete debit in INR and destination credit.
            Use zero for a confirmed zero charge. Blank terms stay unknown.
          </p>
          <Link to={'/case/' + id + '/documents'}>
            Upload or paste a bank quotation
          </Link>
          <form
            className="work-form two-cols"
            key={c.revision + '-' + selected}
            onSubmit={(e) => {
              const f = form(e)
              const charges = Object.fromEntries(
                chargeKeys.filter((k) => f[k] !== '').map((k) => [k, f[k]]),
              )
              void action.run(() =>
                api(path + '/offers', 'POST', {
                  revision: c.revision,
                  provider: f.provider,
                  beneficiary: f.beneficiary,
                  currency: f.currency,
                  net: f.net || null,
                  debit: f.debit || null,
                  rate: f.rate || null,
                  eta: f.eta || null,
                  expiry: f.expiry || null,
                  charges,
                }),
              )
            }}
          >
            <Field
              label="Provider name"
              name="provider"
              initial={value('provider')}
            />
            <Field
              label="Quoted beneficiary"
              name="beneficiary"
              initial={value('beneficiary')}
            />
            <Field
              label="Net credit currency"
              name="currency"
              initial={value('net_currency') || c.currency}
            >
              <option value="">Select currency</option>
              {currencies.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </Field>
            {[
              ['debit', 'Total INR debit'],
              ['net', 'Net recipient credit'],
              ['rate', 'Quoted INR exchange rate'],
              ...chargeKeys.map((k) => [k, k + ' charge (INR)']),
            ].map(([k, label]) => (
              <Field
                key={k}
                label={label}
                name={k}
                initial={doc.data?.kind === 'bank quotation' ? value(k) : ''}
                type="number"
                required={false}
              />
            ))}
            <Field
              label="Expected receipt"
              name="eta"
              type="date"
              initial={value('eta')}
              required={false}
            />
            <Field
              label="Valid through"
              name="expiry"
              type="date"
              initial={value('expiry')}
              required={false}
            />
            <button className="primary" disabled={action.busy}>
              Save bank quote
            </button>
          </form>
          <div className="records">
            {c.offers.map((o) => (
              <div key={o.id}>
                <strong>{o.provider}</strong> · {money(o.debit)} ·{' '}
                {money(o.net, o.currency)}{' '}
                <button
                  className="quiet"
                  onClick={() => {
                    if (
                      confirm('Remove this quote and invalidate its approval?')
                    )
                      void action.run(() =>
                        api(
                          path + '/offers/' + o.id + '?revision=' + c.revision,
                          'DELETE',
                        ),
                      )
                  }}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        </Card>
      )}
      {section === 'recommendations' && (
        <Card title="Route recommendation">
          {owner && (
            <button
              className="primary"
              disabled={action.busy}
              onClick={() =>
                void action.run(() =>
                  api(path + '/recommend', 'POST', { revision: c.revision }),
                )
              }
            >
              Compare current quotes
            </button>
          )}
          {rec ? (
            <>
              <div className="outcome">
                <div>
                  <h2>
                    {w
                      ? w.provider + ' · ' + money(w.debit)
                      : 'No eligible offer'}
                  </h2>
                  <p>
                    {w
                      ? hindi
                        ? 'पूर्ण शुल्क समय पर मिलने का अनुमान है।'
                        : 'Lowest complete debit for the exact net credit within the receipt deadline.'
                      : 'Review the rejected terms below.'}
                  </p>
                  {w && (
                    <p>
                      {money(w.net, w.currency)} · Estimated receipt {w.eta}
                    </p>
                  )}
                  {rec.detail.savings != null && (
                    <p>
                      {money(rec.detail.savings)} below the next eligible offer.
                    </p>
                  )}
                </div>
              </div>
              {rec.detail.rows.map((q) => (
                <div className="record" key={q.id}>
                  <strong>
                    {q.provider} · {money(q.debit)}
                  </strong>
                  <p>
                    {q.reasons.join(' ') || 'Eligible under reviewed terms.'}
                  </p>
                  <small>
                    {q.extra_charges_paise
                      ? money(q.extra_charges_paise) +
                        ' more in listed charges than the lowest-fee eligible offer. '
                      : ''}
                  </small>
                  <small>
                    {Object.entries(
                      c.offers.find((o) => o.id === q.id)?.charges || {},
                    )
                      .map(([k, n]) => k + ' ' + money(n))
                      .join(' · ')}
                  </small>
                </div>
              ))}
              <button className="outline" onClick={() => setHindi(!hindi)}>
                {hindi ? 'English' : 'हिन्दी'}
              </button>
            </>
          ) : (
            <p>
              Compare the reviewed bill and provider quotations to generate a
              current recommendation.
            </p>
          )}
        </Card>
      )}
      {section === 'family' && (
        <Card title="Family approval">
          {owner ? (
            <>
              <form
                className="work-form"
                onSubmit={(e) => {
                  const f = form(e)
                  void action.run(
                    () =>
                      api<{ url: string }>(path + '/shares', 'POST', {
                        email: f.email,
                      }),
                    (r) => setShareUrl(r.url),
                  )
                }}
              >
                <Field
                  label="Parent or sponsor email"
                  name="email"
                  type="email"
                />
                <button className="primary">Create 7-day invitation</button>
              </form>
              {shareUrl && (
                <label className="input-field">
                  Share this private link
                  <input
                    readOnly
                    value={shareUrl}
                    onFocus={(e) => e.target.select()}
                  />
                </label>
              )}
              {c.shares.map((sh) => (
                <div key={sh.id} className="record">
                  {sh.email} ·{' '}
                  {sh.revoked ? 'Revoked' : 'Expires ' + day(sh.expires)}
                  {!sh.revoked && (
                    <button
                      className="quiet"
                      onClick={() =>
                        void action.run(
                          () => api(path + '/shares/' + sh.id, 'DELETE'),
                          () => setShareUrl(''),
                        )
                      }
                    >
                      Revoke access
                    </button>
                  )}
                </div>
              ))}
            </>
          ) : rec?.offer_id ? (
            <form
              className="work-form"
              onSubmit={(e) => {
                const f = form(e)
                void action.run(() =>
                  api(path + '/approvals', 'POST', {
                    ...f,
                    revision: c.revision,
                    recommendation_id: rec.id,
                  }),
                )
              }}
            >
              <p>
                {w?.provider} · {money(w?.debit ?? null)} · {c.deadline}
              </p>
              <Field label="Decision" name="decision">
                <option value="approve">Approve</option>
                <option value="reject">Reject</option>
                <option value="correct">Request correction</option>
              </Field>
              <Field label="Note" name="note" required={false} />
              <button className="primary">Submit family decision</button>
            </form>
          ) : (
            <p>Waiting for an eligible recommendation.</p>
          )}
          <h3>Current approvals</h3>
          {c.approvals.length ? (
            c.approvals.map((a, i) => (
              <p key={i}>
                {a.decision} · {a.note}
              </p>
            ))
          ) : (
            <p>No current family decision.</p>
          )}
        </Card>
      )}
      {section === 'handoff' && owner && (
        <Card title="Authorised provider handoff">
          <p>
            Flywire sandbox · {config.data?.flywire || 'Checking connection…'}
          </p>
          <p>
            The partner handles identity checks, final pricing and settlement.
            Live financial processing is disabled.
          </p>
          <button
            className="primary"
            disabled={
              !w ||
              !config.data?.flywire.startsWith('configured') ||
              action.busy
            }
            onClick={() => {
              if (
                confirm(
                  'Share the reviewed amount and any required payment reference with the mapped Flywire sandbox portal?',
                )
              )
                void action.run(
                  () =>
                    api<{ redirect: string | null; state: string }>(
                      path + '/handoff',
                      'POST',
                      { revision: c.revision },
                    ),
                  (r) => {
                    if (r.redirect) location.assign(r.redirect)
                    else navigate('/payments')
                  },
                )
            }}
          >
            Create sandbox session
          </button>
          <Link to="/payments">Track payment requests</Link>
        </Card>
      )}
      {section === 'report' && (
        <Card title="Family comparison report">
          <p>
            {c.institution} · {money(c.amount, c.currency || 'GBP')} · Deadline{' '}
            {c.deadline || 'Awaiting review'}
          </p>
          <p>
            {w
              ? 'Selected provider: ' + w.provider
              : 'Awaiting eligible recommendation'}
          </p>
          <a className="primary" href={'/api/v1' + path + '/report.pdf'}>
            Download PDF
          </a>
        </Card>
      )}
    </>
  )
}
