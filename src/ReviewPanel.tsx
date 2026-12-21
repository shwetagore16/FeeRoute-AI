import {
  ArrowRight,
  Check,
  CheckCircle2,
  FileSearch,
  ListChecks,
  Pencil,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { useState } from 'react'
import { formatDate, gbp, type Key, type Review } from './model'
const names: Record<Key, string> = {
  due: 'Instalment due now',
  deadline: 'Receipt deadline',
  reference: 'Payment reference',
  annual: 'Annual tuition',
  paid: 'Prior deposit',
}
export function fieldValue(key: Key, v: number | string) {
  return key === 'deadline'
    ? formatDate(String(v))
    : key === 'reference'
      ? String(v)
      : gbp(Number(v))
}
type Props = {
  review: Review
  confirmed: boolean
  confirm: (c: boolean) => void
  edit: () => void
  compare: () => void
  busy: boolean
  scenario: () => void
}
export function ReviewPanel({
  review: r,
  confirmed,
  confirm,
  edit,
  compare,
  busy,
  scenario,
}: Props) {
  const [focus, setFocus] = useState<number[]>([])
  const conflicts = r.issues.flatMap((i) => i.lines)
  return (
    <div className="workspace-grid review-grid">
      <section className="panel">
        <div className="panel-title">
          <div className="title-group">
            <span className="tile-icon">
              <FileSearch size={20} />
            </span>
            <h2>Source evidence</h2>
          </div>
          <button className="quiet" onClick={edit}>
            <Pencil size={14} />
            Edit text
          </button>
        </div>
        <p className="muted small inner-copy">
          Select an extracted field to highlight its source line.
        </p>
        <ol className="evidence">
          {r.lines.map((line) => (
            <li
              key={line.index}
              className={
                focus.includes(line.index)
                  ? 'highlight'
                  : conflicts.includes(line.index)
                    ? 'conflict'
                    : ''
              }
            >
              <span>{String(line.index + 1).padStart(2, '0')}</span>
              {line.text}
            </li>
          ))}
        </ol>
        {r.issues.length > 0 && (
          <div className="issues" role="alert">
            <h3>
              <TriangleAlert size={17} />
              Correction required
            </h3>
            {r.issues.map((i, j) => (
              <p key={j}>
                {i.message}{' '}
                {i.lines.length > 0 && (
                  <button onClick={() => setFocus(i.lines)}>
                    Line {i.lines.map((x) => x + 1).join(', ')}
                  </button>
                )}
              </p>
            ))}
            <button className="outline" onClick={edit}>
              Correct letter
            </button>
          </div>
        )}
      </section>
      <section className="panel">
        <div className="panel-title">
          <div className="title-group">
            <span className="tile-icon">
              <ListChecks size={20} />
            </span>
            <h2>Decision details</h2>
          </div>
        </div>
        <div className="field-list">
          {(Object.keys(names) as Key[]).map((key) => {
            const f = r.fields[key]
            return f ? (
              <button
                key={key}
                className={focus.includes(f.line) ? 'active' : ''}
                onClick={() => setFocus([f.line])}
              >
                <span>
                  {names[key]}
                  {(key === 'annual' || key === 'paid') && (
                    <small>Context only</small>
                  )}
                </span>
                <strong>{fieldValue(key, f.value)}</strong>
              </button>
            ) : (
              <div key={key} className="missing">
                <span>{names[key]}</span>
                <span>See letter</span>
              </div>
            )
          })}
        </div>
        <div
          className={'bank-check ' + (!r.beneficiary.matched ? 'warning' : '')}
        >
          <ShieldCheck size={19} />
          <div>
            <strong>
              {r.beneficiary.matched
                ? 'Beneficiary match'
                : 'Beneficiary mismatch'}{' '}
              · simulated
            </strong>
            <p>
              Directory {r.beneficiary.directory_id}
              <br />
              Bank fixture {r.beneficiary.bank_id}
            </p>
          </div>
        </div>
        {!r.beneficiary.matched && (
          <button className="quiet inner-copy" onClick={scenario}>
            Choose a matching bank fixture
          </button>
        )}
        <div className="confirm-block">
          <label>
            <input
              type="checkbox"
              checked={confirmed}
              disabled={!r.ready || !r.beneficiary.matched}
              onChange={(e) => confirm(e.target.checked)}
            />
            <span>
              I confirm the instalment, receipt deadline and reference.
            </span>
          </label>
          <button
            className="primary full"
            disabled={!confirmed || busy || !r.ready || !r.beneficiary.matched}
            onClick={compare}
          >
            {busy ? <Check size={16} /> : <CheckCircle2 size={16} />}Compare
            offers
            <ArrowRight size={16} />
          </button>
        </div>
      </section>
    </div>
  )
}
