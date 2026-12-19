import { Comparison } from './Visuals'
import { useEffect, useRef } from 'react'
import { animate, useInView, useReducedMotion } from 'motion/react'
import type { CaseBundle } from '../types/contracts'
import { cash } from './format'
import { useText } from './language'
export default function Overview({ item }: { item: CaseBundle }) {
  const t = useText(),
    s = item.strategy,
    r = s.recommendation
  const forecast = item.forecast.stores.find(
    (f) => f.store_id === s.receiving_store,
  )
  const amount = useRef<HTMLSpanElement>(null)
  const seen = useInView(amount, { once: true })
  const reduced = useReducedMotion()
  useEffect(() => {
    if (!seen || reduced) return
    const node = amount.current!
    const controls = animate(0, r.expected_gain_cny, {
      duration: 0.85,
      ease: 'easeOut',
      onUpdate: (value) => {
        node.textContent = cash(value)
      },
    })
    return () => {
      controls.stop()
      node.textContent = cash(r.expected_gain_cny)
    }
  }, [seen, reduced, r.expected_gain_cny])
  return (
    <section
      id="overview"
      tabIndex={-1}
      className={seen ? 'band seen' : 'band'}
    >
      <small>
        {t('Overview')} · {item.caseId} / {t('Simulated data')}
      </small>
      <div className="brief">
        <div>
          <h2>
            {t('Transfer')} {r.transfer_quantity}{' '}
            {t('Normalized units').toLowerCase()}
          </h2>
          <p>
            {t('Store')} {s.receiving_store} · {forecast?.stockout_hours}{' '}
            {t('hours out of stock in the observed period').toLowerCase()}
          </p>
          <div className="journey">
            {t('Store')} {s.source_store}
            <i />
            {t('Store')} {s.receiving_store}
          </div>
          <h3>{t(r.strategy)}</h3>
        </div>
        <div>
          <p>{t('Estimated additional contribution')}</p>
          <strong aria-label={cash(r.expected_gain_cny)}>
            <span aria-hidden="true" ref={amount}>
              {cash(r.expected_gain_cny)}
            </span>
          </strong>
          <Comparison
            values={[
              s.baseline.expected_contribution_cny,
              r.expected_contribution_cny,
            ]}
          />
          <p>{t('model')}</p>
          <details>
            <summary>{t('Why this number?')}</summary>
            {t('gain')} {cash(r.expected_contribution_cny)} −{' '}
            {cash(s.baseline.expected_contribution_cny)} ≈{' '}
            {cash(r.expected_gain_cny)}
          </details>
        </div>
      </div>
      <p className="notice">
        {t('Human review required')} · {t('Limited receiver history')} —{' '}
        {t('check')}
      </p>
    </section>
  )
}
