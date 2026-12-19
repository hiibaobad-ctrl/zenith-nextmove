import type { EvidenceGraph } from '../types/contracts'
import { cash } from './format'
import { useText } from './language'
export function Comparison({
  values,
  original = false,
}: {
  values: number[]
  original?: boolean
}) {
  const t = useText()
  const low = Math.min(0, ...values),
    high = Math.max(0, ...values),
    range = high - low || 1
  return (
    <div className="compare">
      {values.map((v, i) => (
        <div key={i}>
          <div className="line">
            <span>
              {t(
                original
                  ? i
                    ? 'Selected'
                    : 'Original'
                  : i
                    ? 'Expected contribution'
                    : 'Hold stock',
              )}
            </span>
            <b>{cash(v)}</b>
          </div>
          <div className="measure">
            <i
              style={{
                left: ((Math.min(v, 0) - low) / range) * 100 + '%',
                width: (Math.abs(v) / range) * 100 + '%',
              }}
            />
          </div>
        </div>
      ))}
    </div>
  )
}
const positions: Record<string, number[]> = {
  historical: [12, 8],
  model: [50, 8],
  assumptions: [88, 8],
  receiver_forecast: [12, 27],
  source_forecast: [50, 27],
  receiver_uncertainty: [12, 46],
  source_uncertainty: [50, 46],
  scenarios: [31, 63],
  strategies: [62, 63],
  objective: [88, 63],
  verification: [88, 86],
  decision: [57, 86],
  review: [12, 86],
}
export function Network({ graph }: { graph: EvidenceGraph }) {
  const t = useText()
  return (
    <div className="network">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        {graph.edges.map((e) => {
          const a = positions[e.source],
            b = positions[e.target]
          if (!a || !b) return null
          const bend =
            e.source === 'assumptions' && e.target === 'verification'
              ? 13
              : e.target === 'review' && e.source === 'source_uncertainty'
                ? -40
                : 0
          return (
            <path
              key={e.id}
              d={`M${a[0]} ${a[1]} Q${(a[0] + b[0]) / 2 + bend} ${(a[1] + b[1]) / 2} ${b[0]} ${b[1]}`}
            />
          )
        })}
      </svg>
      {graph.nodes.map((n) => {
        const pos = positions[n.id]
        return (
          pos && (
            <div key={n.id} style={{ left: pos[0] + '%', top: pos[1] + '%' }}>
              {t(n.label)}
              <br />
              <small>{t(n.status)}</small>
            </div>
          )
        )
      })}
    </div>
  )
}
