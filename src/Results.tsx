import { useState } from 'react'
import {
  ArrowRight,
  CheckCircle2,
  FileText,
  LockKeyhole,
  Printer,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  TriangleAlert,
} from 'lucide-react'
import { formatDate, gbp, inr, type Result, type Review } from './model'
export function PrivateNotice() {
  return (
    <section className="panel private-notice">
      <span className="tile-icon">
        <LockKeyhole size={22} />
      </span>
      <h2>Private comparison</h2>
      <strong>Unavailable in this browser demo</strong>
      <p>
        The separate CoFHE project compares encrypted provider submissions. A
        live network and authorised viewer are not connected here.
      </p>
    </section>
  )
}
export function ComparePanel({
  r,
  summary,
  scenario,
}: {
  r: Result
  summary: () => void
  scenario: () => void
}) {
  const w = r.winner
  return (
    <section className="panel">
      <div className="panel-title">
        <div className="title-group">
          <span className="tile-icon">
            <Scale size={20} />
          </span>
          <h2>Transparent comparison</h2>
        </div>
        <span className="tag">11 Jan 2027</span>
      </div>
      {w ? (
        <div className="outcome">
          <div>
            <small>LOWEST ELIGIBLE DEBIT</small>
            <h2>
              Offer {w.id} <span>·</span> {inr(w.debit!)}
            </h2>
            <p>
              {gbp(w.net!)} expected by {formatDate(w.eta!)}.
              {r.difference !== null && r.difference > 0
                ? ' ' +
                  inr(r.difference) +
                  ' below the next eligible offer (' +
                  r.runner +
                  ').'
                : ''}
            </p>
          </div>
          <CheckCircle2 size={26} />
        </div>
      ) : (
        <div className="issues">
          <h3>
            <TriangleAlert size={18} />
            No offer meets this deadline. Request updated terms from the bank.
          </h3>
        </div>
      )}
      <div className="offer-table">
        <table>
          <caption className="sr-only">
            Simulated terms valid through the stated expiry date, inclusive
          </caption>
          <thead>
            <tr>
              {[
                'Offer',
                'Total debit',
                'Net credit',
                'Est. receipt',
                'Valid through',
                'Decision',
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {r.rows.map((o) => (
              <tr key={o.id} className={o.id === w?.id ? 'winner' : ''}>
                <th>
                  <span className="offer-id">{o.id}</span>
                </th>
                {[
                  o.debit === null ? 'Unknown' : inr(o.debit),
                  o.net === null ? 'Unknown' : gbp(o.net),
                  o.eta ? formatDate(o.eta) : 'Unknown',
                  o.expiry ? formatDate(o.expiry) : 'Unknown',
                  o.reason,
                ].map((v, i) => (
                  <td
                    key={i}
                    data-label={
                      [
                        'Total debit',
                        'Net credit',
                        'Est. receipt',
                        'Valid through',
                        'Decision',
                      ][i]
                    }
                  >
                    {v}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="actions">
        <button className="quiet" onClick={scenario}>
          <SlidersHorizontal size={15} />
          Try another scenario
        </button>
        {w && (
          <button className="primary" onClick={summary}>
            Family summary
            <ArrowRight size={16} />
          </button>
        )}
      </div>
    </section>
  )
}
export function Summary({
  r,
  review,
  hindi,
  toggle,
}: {
  r: Result
  review: Review
  hindi: boolean
  toggle: () => void
}) {
  const [handoff, setHandoff] = useState(false)
  const w = r.winner!
  const due = Number(review.fields.due!.value)
  const ref = String(review.fields.reference!.value)
  const min = r.rows
    .filter((o) => o.debit !== null)
    .sort((a, b) => a.debit! - b.debit!)[0]
  const short = min?.net === null || !min ? 0 : due - min.net
  return (
    <section className="panel summary">
      <div className="panel-title">
        <div className="title-group">
          <span className="tile-icon">
            <FileText size={20} />
          </span>
          <h2>{hindi ? 'परिवार का सारांश' : 'Family summary'}</h2>
        </div>
        <button className="quiet no-print" onClick={() => window.print()}>
          <Printer size={16} />
          Print
        </button>
      </div>
      <div className="summary-body">
        <h3>Demo University · Offer {w.id}</h3>
        <dl>
          {[
            [hindi ? 'देय शुल्क' : 'Instalment bill', gbp(due)],
            [
              hindi ? 'प्राप्ति की अंतिम तिथि' : 'Receipt deadline',
              formatDate(String(review.fields.deadline!.value)),
            ],
            [
              hindi ? 'अनुमानित प्राप्ति' : 'Estimated receipt',
              formatDate(w.eta!),
            ],
            [hindi ? 'कुल डेबिट' : 'Total debit', inr(w.debit!)],
            [
              hindi ? 'संदर्भ' : 'Masked reference',
              ref.slice(0, 3) + '••' + ref.slice(-2),
            ],
          ].map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
        <div className="explain">
          <div>
            <h3>{hindi ? 'परिवार के लिए विवरण' : 'For your family'}</h3>
            <button className="quiet" onClick={toggle}>
              {hindi ? 'English' : 'हिन्दी'}
            </button>
          </div>
          <p lang={hindi ? 'hi' : 'en'}>
            {hindi
              ? 'विकल्प ' +
                w.id +
                ' में ' +
                inr(w.debit!) +
                ' खर्च होंगे। विश्वविद्यालय को ' +
                gbp(due) +
                ' मिलने की अनुमानित तारीख ' +
                formatDate(
                  w.eta!,
                  { day: 'numeric', month: 'long', year: 'numeric' },
                  true,
                ) +
                ' है।'
              : 'Offer ' +
                w.id +
                ' has the lowest debit among the offers expected to deliver the full ' +
                gbp(due) +
                ' by the deadline.'}{' '}
            {short > 0
              ? hindi
                ? 'सबसे सस्ता विकल्प चुनने पर यूनिवर्सिटी को ' +
                  gbp(short) +
                  ' कम मिलेंगे।'
                : 'The cheapest listed offer would leave the university ' +
                  gbp(short) +
                  ' short.'
              : ''}
          </p>
        </div>
        {handoff ? (
          <div className="handoff">
            <h3>
              <ShieldCheck size={18} />
              Authorised dealer bank handoff
            </h3>
            <ol>
              <li>
                Bring the fee letter and confirm the official beneficiary with
                the bank.
              </li>
              <li>
                The bank handles KYC, applicable declarations and final quote
                terms.
              </li>
              <li>
                Review net credit and estimated receipt with the bank. Any
                transfer is handled there.
              </li>
            </ol>
            <strong>Demo complete — no payment made.</strong>
          </div>
        ) : (
          <button className="primary no-print" onClick={() => setHandoff(true)}>
            Preview bank handoff
            <ArrowRight size={16} />
          </button>
        )}
      </div>
    </section>
  )
}
