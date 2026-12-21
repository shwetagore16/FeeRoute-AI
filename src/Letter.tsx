import {
  ArrowRight,
  Building2,
  CalendarDays,
  Check,
  ChevronRight,
  Download,
  FileText,
  GraduationCap,
  Info,
  Landmark,
  LoaderCircle,
  SlidersHorizontal,
  TextCursorInput,
  Upload,
  Wallet,
} from 'lucide-react'
import { useRef } from 'react'
import { SAMPLE } from './model'
export type Mode = 'sample' | 'upload' | 'paste'
type Props = {
  text: string
  mode: Mode
  fileName: string
  busy: boolean
  hindi: boolean
  scenario: string
  setMode: (m: Mode) => void
  edit: (s: string) => void
  upload: (f: File) => void
  analyse: () => void
  scenarios: () => void
}
function MarkedLine({ line }: { line: string }) {
  return (
    <>
      {line
        .split(/(£[\d,]+|\d+ January 2027|FR-\d{4})/g)
        .map((s, i) => (i % 2 ? <strong key={i}>{s}</strong> : s))}
    </>
  )
}
export function Letter(props: Props) {
  const { text, mode, busy, hindi } = props
  const file = useRef<HTMLInputElement>(null)
  const unchanged = text === SAMPLE
  return (
    <div className="workspace-grid">
      <section className="panel letter-panel">
        <div className="panel-title">
          <div className="title-group">
            <span className="tile-icon">
              <FileText size={20} />
            </span>
            <h2>{hindi ? 'शुल्क पत्र' : 'Fee letter'}</h2>
          </div>
          <span className="tag">
            {mode === 'sample'
              ? 'Sample letter'
              : mode === 'upload'
                ? 'PDF input'
                : 'Text input'}
          </span>
        </div>
        <div className="tabs" aria-label="Letter source">
          {(
            [
              ['sample', FileText, 'Sample letter'],
              ['upload', Upload, 'Upload demo PDF'],
              ['paste', TextCursorInput, 'Paste text'],
            ] as const
          ).map(([m, Icon, label]) => (
            <button
              key={m}
              aria-pressed={mode === m}
              className={mode === m ? 'selected' : ''}
              onClick={() => props.setMode(m)}
            >
              <Icon size={15} />
              {label}
            </button>
          ))}
        </div>
        {mode === 'sample' ? (
          <div className="paper">
            <div className="paper-head">
              <div className="crest">
                <Landmark size={22} />
              </div>
              <div>
                <strong>Demo University</strong>
                <small>STUDENT FINANCE OFFICE</small>
              </div>
              <span className="paper-country">United Kingdom</span>
            </div>
            <p className="paper-subject">Tuition payment letter</p>
            <div className="paper-lines">
              {text.split('\n').map((s, i) => (
                <p key={i}>
                  <MarkedLine line={s} />
                </p>
              ))}
            </div>
            <div className="paper-foot">
              <span className="paper-dot" /> Synthetic document
            </div>
          </div>
        ) : (
          <div className="edit-area">
            {mode === 'upload' && (
              <>
                <input
                  ref={file}
                  type="file"
                  accept=".pdf,application/pdf"
                  aria-label="Select demo PDF"
                  hidden
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    e.target.value = ''
                    if (f) props.upload(f)
                  }}
                />
                <button
                  className="upload-zone"
                  disabled={busy}
                  onClick={() => file.current?.click()}
                >
                  <Upload size={23} />
                  <strong>{props.fileName || 'Choose a synthetic PDF'}</strong>
                  <small>Selectable text · up to 2 MB and 8 pages</small>
                </button>
              </>
            )}
            <label htmlFor="source-text">
              {mode === 'upload' ? 'Extracted text' : 'Synthetic letter text'}
            </label>
            <textarea
              id="source-text"
              spellCheck={false}
              placeholder="Paste one fee instruction per line…"
              value={text}
              onChange={(e) => props.edit(e.target.value)}
              maxLength={16000}
            />
            <small className="muted">
              Use synthetic details only. Documents are processed in memory.
            </small>
          </div>
        )}
        <div className="actions">
          <div className="downloads">
            <Download size={14} />
            <span>Sample</span>
            <a href="/samples/Fee_Letter.pdf" download>
              PDF
            </a>
            <span>·</span>
            <a href="/samples/Fees.txt" download>
              TXT
            </a>
          </div>
          <button
            className="primary"
            disabled={busy || !text.trim()}
            onClick={props.analyse}
          >
            {busy ? <LoaderCircle className="spin" size={16} /> : null}
            {hindi
              ? 'विश्लेषण करें'
              : mode === 'sample' && unchanged
                ? 'Analyse sample'
                : 'Analyse letter'}
            <ArrowRight size={16} />
          </button>
        </div>
      </section>
      <aside className="side-stack">
        <section className="panel brief">
          <div className="panel-title">
            <div className="title-group">
              <span className="tile-icon">
                <Wallet size={20} />
              </span>
              <h2>{hindi ? 'ट्रांसफ़र विवरण' : 'Transfer brief'}</h2>
            </div>
          </div>
          <div className="corridor">
            <div>
              <span className="country-disc india">IN</span>
              <strong>India</strong>
              <small>INR debit</small>
            </div>
            <div className="corridor-line">
              <ArrowRight size={16} />
            </div>
            <div>
              <span className="country-disc uk">UK</span>
              <strong>United Kingdom</strong>
              <small>GBP credit</small>
            </div>
          </div>
          <div className="brief-row">
            <GraduationCap />
            <span>Purpose</span>
            <strong>University tuition</strong>
          </div>
          <div className="brief-row">
            <CalendarDays />
            <span>Exercise date</span>
            <strong>11 Jan 2027</strong>
          </div>
          <div className="brief-row">
            <Building2 />
            <span>Quote set</span>
            <strong>4 simulated offers</strong>
          </div>
          <div className="note">
            <Info size={17} />
            <p>
              We compare the full amount the university receives and when it is
              expected to arrive.
            </p>
          </div>
        </section>
        <button className="scenario-btn" onClick={props.scenarios}>
          <SlidersHorizontal size={17} />
          <span>Try another scenario</span>
          <ChevronRight size={16} />
        </button>
        {props.scenario !== 'standard' && (
          <div className="scenario-loaded">
            <Check size={15} /> Alternate fixture loaded
          </div>
        )}
      </aside>
    </div>
  )
}
