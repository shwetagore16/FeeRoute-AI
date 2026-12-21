import { useEffect, useRef } from 'react'
import { X, ChevronRight } from 'lucide-react'
export const scenarios = [
  ['standard', 'Friday · 15 January', 'Original letter and all four quotes'],
  [
    'early',
    'Thursday · 14 January',
    'Move the receipt deadline forward one day',
  ],
  ['none', 'Wednesday · 13 January', 'Test a tighter receipt deadline'],
  ['conflict', 'Conflicting deadlines', 'Add a second receipt instruction'],
  ['mismatch', 'Beneficiary mismatch', 'Change the simulated bank destination'],
  ['expired', 'Expired offers', 'Move all quote expiries to 10 January'],
  ['missing', 'Incomplete quote', 'Remove Offer C’s confirmed net credit'],
] as const
export function Scenario({
  active,
  select,
  close,
}: {
  active: string
  select: (key: string) => void
  close: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
      aria-labelledby="scenario-title"
    >
      <div className="dialog-inner">
        <div className="flex justify-between items-center">
          <h2 id="scenario-title">Try another scenario</h2>
          <button
            className="icon-btn"
            onClick={close}
            aria-label="Close scenarios"
          >
            <X size={18} />
          </button>
        </div>
        <p className="muted small">
          Load a synthetic fixture and analyse the letter again.
        </p>
        <div className="scenario-list">
          {scenarios.map(([key, name, note]) => (
            <button
              key={key}
              aria-pressed={active === key}
              onClick={() => select(key)}
            >
              <span>
                <strong>{name}</strong>
                <small>{note}</small>
              </span>
              <ChevronRight size={16} />
            </button>
          ))}
        </div>
      </div>
    </dialog>
  )
}
