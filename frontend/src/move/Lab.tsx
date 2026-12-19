import { Comparison } from './Visuals'
import { Delivery, LiveControls } from './LiveControls'
import { apiUrl, defaults, payload, simulate, type LiveResult } from './live'
import './live.css'
import { useEffect, useState } from 'react'
import type { CaseBundle, Counterfactual } from '../types/contracts'
import { useText } from './language'
import { cash } from './format'
import Evidence from './Evidence'
function Choices({
  item,
  choose,
  variable,
  setVariable,
  selected,
}: {
  item: CaseBundle
  choose: (i: number) => void
  variable: string
  setVariable: (s: string) => void
  selected: number
}) {
  const t = useText(),
    rows = item.counterfactual.counterfactuals
  function label(x: Counterfactual) {
    if (typeof x.value === 'string') return t(x.value)
    if (variable.includes('cost')) return cash(x.value)
    return (
      x.value +
      (variable.includes('minutes')
        ? ' ' + t('min')
        : variable.includes('multiplier')
          ? '×'
          : '')
    )
  }
  return (
    <>
      <label>
        {t('Variable')}
        <select
          value={variable}
          onChange={(e) => {
            setVariable(e.target.value)
            choose(-1)
          }}
        >
          {[...new Set(rows.map((x) => x.variable))].map((v) => (
            <option key={v} value={v}>
              {t(v)}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t('Scenario')}
        <select
          value={selected}
          onChange={(e) =>
            choose(e.target.value === '' ? -1 : Number(e.target.value))
          }
        >
          <option value="-1">{t('Original')}</option>
          {rows.map(
            (x, i) =>
              x.variable === variable && (
                <option key={i} value={i}>
                  {label(x)}
                </option>
              ),
          )}
        </select>
      </label>
      {variable === 'delivery_minutes' && (
        <Delivery
          minutes={Number(
            rows[selected]?.value ?? item.strategy.assumptions.transfer_minutes,
          )}
          step={15}
          change={(v) =>
            choose(
              rows.findIndex(
                (row) => row.variable === variable && row.value === v,
              ),
            )
          }
        />
      )}
      <p>
        {t('pick')} {variable.includes('cost') && t('cost')}
      </p>
    </>
  )
}
function Decision({
  item,
  cases,
  switchTo,
  live,
  setLive,
}: {
  live: boolean
  setLive: (on: boolean) => void
  item: CaseBundle
  cases: CaseBundle[]
  switchTo: (id: string) => void
}) {
  const t = useText(),
    s = item.strategy,
    base = s.recommendation,
    rows = item.counterfactual.counterfactuals
  const [variable, setVariable] = useState(rows[0]?.variable ?? ''),
    [index, choose] = useState(-1)
  const [inputs, update] = useState(() => defaults(item))
  const [failed, fail] = useState(false)
  const [result, save] = useState<LiveResult & { body: string }>()
  const body = live ? payload(item.caseId, inputs) : null
  useEffect(() => {
    if (!body) return
    const controller = new AbortController()
    let active = true
    const timeout = setTimeout(() => controller.abort(), 15000)
    const timer = setTimeout(() => {
      simulate(item, body, controller.signal)
        .then((data) => {
          if (active) save({ ...data, body })
        })
        .catch(() => {
          if (active) {
            fail(true)
            setLive(false)
            save(undefined)
          }
        })
        .finally(() => clearTimeout(timeout))
    }, 250)
    return () => {
      active = false
      clearTimeout(timeout)
      clearTimeout(timer)
      controller.abort()
    }
  }, [item, body, setLive])
  function mode(on: boolean) {
    fail(false)
    if (on !== live) save(undefined)
    setLive(on)
  }
  const current = live && result?.body === body ? result : undefined
  const decision = current?.decision ?? s
  const x = live ? undefined : rows[index],
    r = live
      ? current?.decision.recommendation
      : x
        ? x.alternatives?.find(
            (y) =>
              y.strategy === x.updated_strategy &&
              y.transfer_quantity === x.updated_quantity &&
              y.discount === x.updated_discount &&
              y.expected_contribution_cny === x.expected_contribution_cny,
          )
        : base
  const a = x?.assumptions ?? decision.assumptions
  const diff =
    x?.contribution_difference_cny ??
    (r ? r.expected_contribution_cny - base.expected_contribution_cny : 0)
  const signed = (n: number) => (n > 0 ? '+' + n : String(n))
  const alternative = (x?.alternatives ?? decision.alternatives)
    .filter((y) => y.strategy !== r?.strategy)
    .sort((u, v) => v.risk_adjusted_score - u.risk_adjusted_score)[0]
  const review = x?.review_required ?? decision.requires_human_review
  return (
    <>
      <section id="decision-lab" className="lab band">
        <small>
          {t('Simulated data')} ·{' '}
          {t(live ? 'Live Simulation' : 'Precomputed simulations')}
        </small>
        <h2>{t('Decision Lab')}</h2>
        <div className="modes">
          <button aria-pressed={!live} onClick={() => mode(false)}>
            {t('Demo Mode')}
          </button>
          <button
            disabled={!apiUrl}
            aria-pressed={live}
            onClick={() => mode(true)}
          >
            {t('Live Simulation')}
          </button>
        </div>
        <p>
          {t(
            live
              ? 'liveHint'
              : !apiUrl
                ? 'offlineHint'
                : 'Change one condition to compare its effect.',
          )}
        </p>
        {failed && (
          <p role="alert" className="liveMessage">
            {t('liveFailed')}{' '}
            <button onClick={() => mode(true)}>{t('Retry')}</button>
          </p>
        )}
        <div className="split">
          <aside>
            <label>
              {t('Business case')}
              <select
                value={item.caseId}
                onChange={(e) => switchTo(e.target.value)}
              >
                {cases.map((c) => (
                  <option key={c.caseId} value={c.caseId}>
                    {c.caseId} · {t('Product')} {c.historical.product_id}
                  </option>
                ))}
              </select>
            </label>
            <p>
              {item.historical.date} · {item.historical.decision_time} · #
              {s.source_store} → #{s.receiving_store}
            </p>
            {live ? (
              <LiveControls
                inputs={inputs}
                update={update}
                reset={() => update(defaults(item))}
              />
            ) : rows.length ? (
              <Choices
                {...{ item, variable, setVariable, choose, selected: index }}
              />
            ) : (
              <p>{t('Scenario unavailable')}</p>
            )}
            {r && (
              <>
                <Comparison
                  key={index}
                  original
                  values={[
                    base.expected_contribution_cny,
                    r.expected_contribution_cny,
                  ]}
                />
                <table>
                  <thead>
                    <tr>
                      <th />
                      <th>{t('Original')}</th>
                      <th>{t('Selected')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {['Strategy', 'Transfer', 'Discount', 'Contribution'].map(
                      (k, i) => (
                        <tr key={k}>
                          <th>{t(k)}</th>
                          {[base, r].map((y, j) => (
                            <td key={j}>
                              {
                                [
                                  t(y.strategy),
                                  y.transfer_quantity,
                                  y.discount * 100 + '%',
                                  cash(y.expected_contribution_cny),
                                ][i]
                              }
                            </td>
                          ))}
                        </tr>
                      ),
                    )}
                  </tbody>
                </table>
                {(x || live) && (
                  <>
                    <p>
                      {t('Strategy')} ·{' '}
                      {t(
                        (x?.strategy_changed ?? r.strategy !== base.strategy)
                          ? 'Changed'
                          : 'Unchanged',
                      )}
                      <br />
                      {t('Action')} ·{' '}
                      {t(
                        (x?.action_changed ??
                          (r.transfer_quantity !== base.transfer_quantity ||
                            r.discount !== base.discount))
                          ? 'Changed'
                          : 'Unchanged',
                      )}
                    </p>
                    <b>
                      {t('Difference')} ·{' '}
                      {signed(r.transfer_quantity - base.transfer_quantity)}{' '}
                      {t('Normalized units')} / {diff > 0 ? '+' : ''}
                      {cash(diff)}
                    </b>
                  </>
                )}
                <details>
                  <summary>{t('Why this number?')}</summary>
                  {t('model')} {t('score')}
                </details>
              </>
            )}
          </aside>
          {live && !current ? (
            <p role="status">
              {t(body ? 'Calculating and checking evidence…' : 'invalidInputs')}
            </p>
          ) : !r || (!live && index !== -1 && x?.variable !== variable) ? (
            <button onClick={() => choose(-1)}>
              {t('Scenario unavailable')} · {t('Back')}
            </button>
          ) : (
            <article aria-live="polite">
              <div className="outcome" key={index}>
                <div className="line">
                  <small>
                    {t(live ? 'Live Simulation' : x ? 'sim' : 'plain')}
                  </small>
                  <span className="review">
                    {t(review ? 'Human review required' : 'No review flagged')}
                  </span>
                </div>
                <h2>{t(r.strategy)}</h2>
                <div className="route">
                  #{s.source_store} <i /> {r.transfer_quantity}{' '}
                  {t('Normalized units')} <i /> → #{s.receiving_store}
                </div>
                <div className="metrics">
                  {Object.entries({
                    'Expected contribution': cash(r.expected_contribution_cny),
                    'Expected gain': cash(r.expected_gain_cny),
                    'Worst contribution': cash(r.worst_contribution_cny),
                    'Maximum regret': cash(r.maximum_regret_cny),
                    'Expected unsold': r.expected_unsold.toFixed(2),
                    'Expected unmet demand': r.expected_unmet.toFixed(2),
                  }).map(([k, v]) => (
                    <div key={k}>
                      {t(k)}
                      <strong>{v}</strong>
                    </div>
                  ))}
                </div>
              </div>
              <p>
                {t('Unsold reduction')} · {r.unsold_reduction.toFixed(2)}{' '}
                {t('Normalized units').toLowerCase()}
              </p>
              <p>{t('model')}</p>
              <p>{t('check')}</p>
              <details>
                <summary>
                  {t('Why this decision?')} · {t('Why this number?')}
                </summary>
                <p>{t('why')}</p>
                <p>{t('risk')}</p>
                <p>{t('score')}</p>
                <div className="line">
                  {t('Risk-adjusted score')}
                  <b>{r.risk_adjusted_score.toFixed(2)}</b>
                </div>
                {alternative && (
                  <div className="line">
                    {t('Risk-adjusted score')} · {t(alternative.strategy)}
                    <b>{alternative.risk_adjusted_score.toFixed(2)}</b>
                  </div>
                )}
                <h3>{t('Assumptions')}</h3>
                <p>{t('cost')}</p>
                {Object.entries({
                  'Selling price': cash(a.selling_price),
                  'Fixed cost': cash(a.fixed_transfer_cost),
                  'Variable cost': cash(a.variable_transfer_cost),
                  'Disposal cost': cash(a.disposal_cost),
                  'Transfer cost': cash(r.transfer_cost_cny),
                  'Conversion per normalized unit': a.units_per_normalized,
                  Capacity: a.capacity,
                  'Source stock': x?.source_stock ?? decision.source_stock,
                  'Receiver stock':
                    x?.receiver_stock ?? decision.receiver_stock,
                  Reserve: a.source_reserve,
                  'Delivery minutes': a.transfer_minutes,
                  'Minutes remaining': a.remaining_minutes,
                  risk_aversion: a.risk_aversion,
                  markdown_elasticity: a.markdown_elasticity,
                }).map(([k, v]) => (
                  <div key={k} className="line">
                    {t(k)}
                    <b>{v}</b>
                  </div>
                ))}
              </details>
            </article>
          )}
        </div>
      </section>
      {(!live || current) && (
        <Evidence
          live={live}
          item={
            current
              ? { ...item, strategy: decision, evidence: current.graph }
              : item
          }
          assumptions={a}
        />
      )}
    </>
  )
}
export default function Lab({ cases }: { cases: CaseBundle[] }) {
  // Hash navigation can run before the contracts and lazy workspace have loaded.
  useEffect(() => {
    const section = location.hash.slice(1) || location.pathname.replace(/^\/|\/$/g, '')
    if (['overview', 'decision-lab', 'evidence'].includes(section)) {
      document.getElementById(section)?.scrollIntoView({ behavior: 'instant' })
    }
  }, [])
  const [live, setLive] = useState(false)
  const [id, switchTo] = useState('NM-001')
  const item = cases.find((c) => c.caseId === id) ?? cases[0]
  return (
    <Decision key={item.caseId} {...{ item, cases, switchTo, live, setLive }} />
  )
}
