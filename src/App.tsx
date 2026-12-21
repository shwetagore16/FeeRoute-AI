import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronDown,
  FlaskConical,
  Globe2,
  Languages,
  LockKeyhole,
  RotateCcw,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { Letter, type Mode } from './Letter'
import { RouteArt } from './RouteArt'
import { ReviewPanel } from './ReviewPanel'
import { ComparePanel, PrivateNotice, Summary } from './Results'
import { Scenario } from './Scenario'
import {
  formatDate,
  gbp,
  request,
  SAMPLE,
  type Review,
  type Result,
  type Recipient,
  type Terms,
} from './model'

export default function App() {
  const [step, setStep] = useState(0),
    [text, setText] = useState(SAMPLE),
    [mode, setMode] = useState<Mode>('sample')
  const [review, setReview] = useState<Review | null>(null),
    [result, setResult] = useState<Result | null>(null)
  const [confirmed, setConfirmed] = useState(false),
    [busy, setBusy] = useState(false),
    [hindi, setHindi] = useState(false)
  const [error, setError] = useState(''),
    [offline, setOffline] = useState(false),
    [privateMode, setPrivate] = useState(false)
  const [scenario, setScenario] = useState('standard'),
    [showScenarios, setShowScenarios] = useState(false)
  const [recipient, setRecipient] = useState<Recipient>('match'),
    [terms, setTerms] = useState<Terms>('standard')
  const [fileName, setFileName] = useState('')
  const version = useRef(0)
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok || (await res.json()).status !== 'ready') throw Error()
      })
      .catch(() => {
        if (!controller.signal.aborted) setOffline(true)
      })
    return () => controller.abort()
  }, [])
  function clear() {
    version.current++
    setBusy(false)
    setConfirmed(false)
    setReview(null)
    setResult(null)
    setStep(0)
    setError('')
  }
  function edit(value: string) {
    clear()
    setText(value)
    setScenario('custom')
  }
  function loadScenario(key: string) {
    clear()
    setPrivate(false)
    setScenario(key)
    setShowScenarios(false)
    setMode('sample')
    setFileName('')
    const shifted = key === 'early' ? '14' : key === 'none' ? '13' : '15'
    setText(
      SAMPLE.replace('15 January', shifted + ' January') +
        (key === 'conflict'
          ? '\nPayment must be received by 22 January 2027.'
          : ''),
    )
    setRecipient(key === 'mismatch' ? 'mismatch' : 'match')
    setTerms(
      key === 'expired'
        ? 'expired'
        : key === 'missing'
          ? 'missing'
          : 'standard',
    )
  }
  function source(next: Mode) {
    if (next === mode) return
    if (next === 'sample') {
      loadScenario('standard')
      return
    }
    clear()
    setMode(next)
    if (next === 'upload') {
      setText('')
      setFileName('')
    }
  }
  async function run<T>(action: () => Promise<T>, onDone: (value: T) => void) {
    const current = ++version.current
    setBusy(true)
    setError('')
    try {
      const data = await action()
      if (current === version.current) {
        setOffline(false)
        onDone(data)
      }
    } catch (e) {
      if (current === version.current) {
        const msg =
          e instanceof Error ? e.message : 'Request failed. Try again.'
        setError(msg)
        setOffline(msg.startsWith('Disconnected'))
      }
    } finally {
      if (current === version.current) setBusy(false)
    }
  }
  function analyse() {
    setConfirmed(false)
    setReview(null)
    setResult(null)
    void run(
      () => request<Review>('analyse', { text, recipient }),
      (data) => {
        setReview(data)
        setStep(1)
      },
    )
  }
  function compare() {
    setResult(null)
    void run(
      () => request<Result>('compare', { text, recipient, terms, confirmed }),
      (data) => {
        setResult(data)
        setStep(2)
      },
    )
  }
  function upload(file: File) {
    clear()
    setFileName('')
    setText('')
    setScenario('custom')
    if (file.size > 2 * 1024 * 1024) {
      setError('The PDF exceeds 2 MB. Choose a smaller PDF or use Paste text.')
      return
    }
    void run(
      () => request<{ text: string }>('pdf', file, true),
      (data) => {
        setText(data.text)
        setFileName(file.name)
      },
    )
  }
  function togglePrivate() {
    clear()
    setPrivate(!privateMode)
    setShowScenarios(false)
  }
  const labels = hindi
    ? ['पत्र', 'समीक्षा', 'तुलना', 'सारांश']
    : ['Letter', 'Review', 'Compare', 'Summary']
  const standard = text === SAMPLE
  const due = review?.fields.due,
    deadline = review?.fields.deadline
  const title = privateMode ? (
    'Private price selection'
  ) : step === 0 ? (
    standard ? (
      <>
        {hindi ? 'क्या पूरे ' : 'Will the full '}
        <em>£5,000</em>
        {hindi
          ? ' शुक्रवार तक\nयूनिवर्सिटी पहुँचेंगे?'
          : ' reach the\nuniversity by Friday?'}
      </>
    ) : hindi ? (
      'विश्वविद्यालय का शुल्क पत्र जाँचें'
    ) : (
      'What does your fee letter require?'
    )
  ) : step === 1 ? (
    hindi ? (
      'अपने शुल्क पत्र का विवरण जाँचें'
    ) : (
      'Check the details in your letter'
    )
  ) : step === 2 ? (
    hindi ? (
      'कौन सा प्रस्ताव समय पर पहुँचता है?'
    ) : (
      'Which offer meets the deadline?'
    )
  ) : hindi ? (
    'परिवार के लिए शुल्क योजना'
  ) : (
    'Your family’s fee plan'
  )
  const sub = privateMode
    ? 'Encrypted comparison of eligible synthetic offers.'
    : step === 0
      ? 'Read the letter, check the deadline and compare bank offers.'
      : step === 1
        ? 'Check the source lines before confirming the payment details.'
        : step === 2 && due && deadline
          ? gbp(Number(due.value)) +
            ' must reach the university by ' +
            formatDate(String(deadline.value)) +
            '.'
          : 'Review the expected credit before speaking to the bank.'
  const available = [true, !!review, !!result, !!result?.winner]
  return (
    <>
      <header className="topbar">
        <div className="shell header-row">
          <a
            className="brand"
            href="./"
            aria-label="FeeRoute home"
            onClick={(e) => {
              e.preventDefault()
              loadScenario('standard')
            }}
          >
            <img src="/route.svg" alt="" />
            FeeRoute
          </a>
          <span className="header-route">
            <Globe2 size={15} /> India <ArrowRight size={13} /> United Kingdom
          </span>
          <div className="header-tools">
            <span className="demo">
              <i />
              Demo mode
            </span>
            <button
              className="language"
              aria-label={hindi ? 'Switch to English' : 'Switch to Hindi'}
              onClick={() => setHindi(!hindi)}
            >
              <Languages size={16} />
              {hindi ? 'हिन्दी' : 'EN'}
              <ChevronDown size={12} />
            </button>
            <button
              className="reset"
              aria-label="Reset"
              onClick={() => {
                loadScenario('standard')
                setHindi(false)
              }}
            >
              <RotateCcw size={15} />
              <span>Reset</span>
            </button>
          </div>
        </div>
      </header>
      <main className="shell">
        <nav className="journey" aria-label="Fee decision progress">
          <ol>
            {labels.map((name, i) => (
              <li
                key={i}
                aria-current={step === i && !privateMode ? 'step' : undefined}
                className={
                  !privateMode && step === i
                    ? 'current'
                    : !privateMode && step > i
                      ? 'done'
                      : ''
                }
              >
                <button
                  disabled={privateMode || !available[i] || busy}
                  onClick={() => {
                    setStep(i)
                    setError('')
                  }}
                >
                  <b>
                    {step > i && !privateMode ? <Check size={13} /> : i + 1}
                  </b>
                  <span>{name}</span>
                </button>
              </li>
            ))}
          </ol>
          <button className="private-switch" onClick={togglePrivate}>
            {privateMode ? <ArrowLeft size={14} /> : <LockKeyhole size={14} />}
            <span>
              {privateMode ? 'Transparent demo' : 'Private comparison'}
            </span>
          </button>
        </nav>
        <div className="hero">
          <div className="hero-copy">
            <div className="hero-label">
              <span />
              UNIVERSITY FEE PLANNER
            </div>
            <h1>{title}</h1>
            <p>{sub}</p>
          </div>
          <RouteArt />
        </div>
        {offline && !error.startsWith('Disconnected') && (
          <div className="alert" role="status">
            <TriangleAlert size={17} />
            Disconnected preview. Start the local Python service to analyse a
            letter.
          </div>
        )}
        {error && (
          <div className="alert" role="alert">
            <TriangleAlert size={17} />
            {error}
          </div>
        )}
        {privateMode ? (
          <PrivateNotice />
        ) : step === 0 ? (
          <Letter
            text={text}
            mode={mode}
            busy={busy}
            fileName={fileName}
            hindi={hindi}
            scenario={scenario}
            setMode={source}
            edit={edit}
            upload={upload}
            analyse={analyse}
            scenarios={() => setShowScenarios(true)}
          />
        ) : step === 1 && review ? (
          <ReviewPanel
            review={review}
            confirmed={confirmed}
            confirm={(v) => {
              version.current++
              setBusy(false)
              setConfirmed(v)
              setResult(null)
            }}
            edit={() => {
              clear()
              setMode('paste')
            }}
            compare={compare}
            busy={busy}
            scenario={() => setShowScenarios(true)}
          />
        ) : step === 2 && result ? (
          <ComparePanel
            r={result}
            summary={() => setStep(3)}
            scenario={() => setShowScenarios(true)}
          />
        ) : step === 3 && result?.winner && review ? (
          <Summary
            r={result}
            review={review}
            hindi={hindi}
            toggle={() => setHindi(!hindi)}
          />
        ) : null}
      </main>
      <footer className="shell">
        <div>
          <ShieldCheck size={15} />
          <span>
            Independent hackathon prototype · Simulated bank quotes · No money
            moves
          </span>
        </div>
        <span className="footer-date">
          <FlaskConical size={14} /> Fixed exercise · 11 Jan 2027
        </span>
      </footer>
      {showScenarios && (
        <Scenario
          active={scenario}
          select={loadScenario}
          close={() => setShowScenarios(false)}
        />
      )}
    </>
  )
}
