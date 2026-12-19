import { Network } from './Visuals'
import { motion, useReducedMotion } from 'motion/react'
import { cash } from './format'
import type { CaseBundle, Assumptions } from '../types/contracts'
import { useText } from './language'
export default function Evidence({
  item,
  assumptions,
  live,
}: {
  live: boolean
  item: CaseBundle
  assumptions: Assumptions
}) {
  const t = useText()
  const reduced = useReducedMotion()
  const graph = item.evidence
  const names = new Map(graph.nodes.map((n) => [n.id, t(n.label)]))
  return (
    <section id="evidence" className="band evidence">
      <small>
        {item.caseId} · {t(live ? 'Live Simulation' : 'Original case')}
      </small>
      <h2>{t('Evidence')}</h2>
      <div className="flow">
        {graph.nodes
          .filter((n) =>
            [
              'historical',
              'receiver_forecast',
              'scenarios',
              'strategies',
              'review',
            ].includes(n.id),
          )
          .map((n, i) => (
            <motion.div
              key={n.id}
              initial={reduced ? false : { opacity: 0, y: 10 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: reduced ? 0 : i * 0.09 }}
            >
              <small>
                {t(
                  n.id === 'review'
                    ? item.strategy.requires_human_review
                      ? 'Human review required'
                      : 'No review flagged'
                    : n.status,
                )}
              </small>
              <br />
              {t(n.label)}
            </motion.div>
          ))}
      </div>
      <div className="timeline">
        <p>
          {t('Computed checks')} ·{' '}
          {t(graph.nodes.find((n) => n.id === 'verification')?.status ?? 'No')}{' '}
          · {t(live ? 'liveGraph' : 'graph')}
        </p>
        <p>
          <b>{t('Real-world checks pending')}</b> · {t('check')}
        </p>
      </div>
      <details>
        <summary>{t('Selected assumptions')}</summary>
        <p>{t('cost')}</p>
        {Object.entries({
          'Selling price': cash(assumptions.selling_price),
          'Fixed cost': cash(assumptions.fixed_transfer_cost),
          'Variable cost': cash(assumptions.variable_transfer_cost),
          'Delivery minutes': assumptions.transfer_minutes,
          Capacity: assumptions.capacity,
          risk_aversion: assumptions.risk_aversion,
        }).map(([k, v]) => (
          <div key={k} className="line">
            {t(k)}
            <b>{v}</b>
          </div>
        ))}
      </details>
      <details>
        <summary>
          {t('Evidence graph')} ·{' '}
          {t(live ? 'Live Simulation' : 'Original case')}
        </summary>
        <Network graph={graph} />
        <details>
          <summary>
            {t(live ? 'Live Simulation' : 'Original case graph')} ·{' '}
            {graph.edge_count}
          </summary>
          {graph.nodes.map((n) => (
            <div className="edge" key={n.id}>
              <b>
                {t(n.label)} · {t(n.status)}
              </b>
              <span>
                {graph.edges
                  .filter((e) => e.source === n.id)
                  .map((e) => (
                    <span key={e.id}> → {names.get(e.target)}</span>
                  ))}
              </span>
            </div>
          ))}
        </details>
      </details>
      <details>
        <summary>{t('See how we know')}</summary>
        <p>
          {t(live ? 'liveGraph' : 'graph')} {t('Graph traceable')} ·{' '}
          {t(item.evidence.traceable ? 'Yes' : 'No')}
        </p>
        <h3>{t('Observed hourly sales')}</h3>
        {item.historical.observations.map((o) => (
          <p key={o.store_id}>
            #{o.store_id} ·{' '}
            {o.hourly_sales
              .map(
                (v, i) =>
                  item.historical.hours[i] + ':00 → ' + Number(v.toFixed(3)),
              )
              .join(' / ')}
          </p>
        ))}
        <h3>
          {t('Forecast and interval')} · {item.forecast.forecast_horizon}
        </h3>
        {item.forecast.stores.map((f) => (
          <p key={f.store_id}>
            #{f.store_id} · {f.forecast.toFixed(2)} ({f.lower.toFixed(2)} –{' '}
            {f.upper.toFixed(2)})
          </p>
        ))}
        <h3>{t('Assumed demand weights · source / receiver')}</h3>
        {item.strategy.scenarios.map((s) => (
          <div className="line" key={s.name}>
            {s.name.split('__').map(t).join(' / ')} <b>{s.weight * 100}%</b>
          </div>
        ))}
      </details>
    </section>
  )
}
