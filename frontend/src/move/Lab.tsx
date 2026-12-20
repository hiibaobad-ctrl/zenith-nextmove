
import { useEffect, useState } from 'react'
import { Comparison } from './Visuals'
import { Delivery, LiveControls } from './LiveControls'
import {
  apiUrl,
  defaults,
  payload,
  simulate,
  type LiveResult,
} from './live'
import './live.css'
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
  const t = useText()
  const rows = item.counterfactual.counterfactuals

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
          onChange={(e) => choose(Number(e.target.value))}
        >
          <option value={-1}>{t('Original')}</option>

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
            rows[selected]?.value ??
              item.strategy.assumptions.transfer_minutes,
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
  const t = useText()
  const s = item.strategy
  const base = s.recommendation
  const rows = item.counterfactual.counterfactuals

  const [variable, setVariable] = useState(rows[0]?.variable ?? '')
  const [index, choose] = useState(-1)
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
      clearTimeout(timeout)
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

  const x = live ? undefined : rows[index]

  const r = live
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

  const assumptions = x?.assumptions ?? decision.assumptions

  const comparisonReady = Boolean(r)

  return (
    <>
      <section id="decision-lab" className="lab band">
        <small>{t('Simulated data')}</small>

        <h2>{t('Decision Lab')}</h2>

        <div className="modes">
          <button
            aria-pressed={!live}
            onClick={() => mode(false)}
          >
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
            <button onClick={() => mode(true)}>
              {t('Retry')}
            </button>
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
              {item.historical.date} · {item.historical.decision_time}
              <br />
              #{s.source_store} → #{s.receiving_store}
            </p>

            {live ? (
              <LiveControls
                inputs={inputs}
                update={update}
                reset={() => update(defaults(item))}
              />
            ) : rows.length ? (
              <Choices
                item={item}
                variable={variable}
                setVariable={setVariable}
                choose={choose}
                selected={index}
              />
            ) : (
              <p>{t('Scenario unavailable')}</p>
            )}

            {comparisonReady && r && (
              <div className="comparison-result">
                <h3>{t('Original')} / {t('Selected')}</h3>

                <Comparison
                  key={index}
                  original
                  values={[
                    base.expected_contribution_cny,
                    r.expected_contribution_cny,
                  ]}
                />

                <div className="line">
                  {t('Original')}
                  <strong>
                    {cash(base.expected_contribution_cny)}
                  </strong>
                </div>

                <div className="line">
                  {t('Selected')}
                  <strong>
                    {cash(r.expected_contribution_cny)}
                  </strong>
                </div>

                <div className="line">
                  {t('Difference')}
                  <strong>
                    {r.expected_contribution_cny -
                      base.expected_contribution_cny >= 0
                      ? '+'
                      : ''}
                    {cash(
                      r.expected_contribution_cny -
                        base.expected_contribution_cny,
                    )}
                  </strong>
                </div>
              </div>
            )}
          </aside>

          {live && !current ? (
            <p role="status">
              {t(body ? 'Calculating and checking evidence…' : 'invalidInputs')}
            </p>
          ) : !r ||
            (!live && index !== -1 && x?.variable !== variable) ? (
            <button onClick={() => choose(-1)}>
              {t('Scenario unavailable')} · {t('Back')}
            </button>
          ) : (
            <article aria-live="polite">
              <div className="outcome" key={index}>
                <small>
                  {t(live ? 'Live Simulation' : x ? 'sim' : 'plain')}
                </small>

                <h2>{t('Recommended action')}</h2>

                <h3>{t(r.strategy)}</h3>

                <div className="route">
                  #{s.source_store}
                  <span>→</span>
                  #{s.receiving_store}
                </div>

                <div className="metrics">
                  <div>
                    {t('Transfer')}
                    <strong>
                      {r.transfer_quantity} {t('Normalized units')}
                    </strong>
                  </div>

                  <div>
                    {t('Expected contribution')}
                    <strong>
                      {cash(r.expected_contribution_cny)}
                    </strong>
                  </div>

                  <div>
                    {t('Expected gain')}
                    <strong>
                      {cash(r.expected_gain_cny)}
                    </strong>
                  </div>
                </div>
              </div>

              <p>{t('model')}</p>

              <details>
                <summary>{t('How is this calculated?')}</summary>

                <p>{t('why')}</p>
                <p>{t('risk')}</p>
                <p>{t('score')}</p>

                <h3>{t('Assumptions')}</h3>

                <p>{t('cost')}</p>

                {Object.entries({
                  'Selling price': cash(assumptions.selling_price),
                  'Fixed cost': cash(assumptions.fixed_transfer_cost),
                  'Variable cost': cash(assumptions.variable_transfer_cost),
                  'Disposal cost': cash(assumptions.disposal_cost),
                  'Transfer cost': cash(r.transfer_cost_cny),
                  'Conversion per normalized unit':
                    assumptions.units_per_normalized,
                  Capacity: assumptions.capacity,
                  'Source stock':
                    x?.source_stock ?? decision.source_stock,
                  'Receiver stock':
                    x?.receiver_stock ?? decision.receiver_stock,
                  Reserve: assumptions.source_reserve,
                  'Delivery minutes': assumptions.transfer_minutes,
                }).map(([key, value]) => (
                  <div key={key} className="line">
                    {t(key)}
                    <b>{value}</b>
                  </div>
                ))}
              </details>

              <section className="strategy-comparison">
                <div className="strategy-heading">
                  <div>
                    <small>{t('Decision intelligence')}</small>
                    <h3>{t('Strategy comparison')}</h3>
                  </div>
                  <span>{decision.alternatives.length} {t('Strategies evaluated')}</span>
                </div>

                {decision.alternatives.map((strategy) => {
                  const recommended =
                    strategy.strategy === decision.recommendation.strategy

                  const contributionWidth = Math.max(
                    0,
                    (strategy.expected_contribution_cny /
                      Math.max(
                        1,
                        ...decision.alternatives.map(
                          (v) => v.expected_contribution_cny,
                        ),
                      )) * 100,
                  )

                  const scoreWidth = Math.max(
                    0,
                    (strategy.risk_adjusted_score /
                      Math.max(
                        1,
                        ...decision.alternatives.map(
                          (v) => v.risk_adjusted_score,
                        ),
                      )) * 100,
                  )

                  return (
                    <div
                      key={strategy.strategy}
                      className={
                        'strategy-option' +
                        (recommended ? ' is-recommended' : '')
                      }
                    >
                      <div className="strategy-option-heading">
                        <strong>{t(strategy.strategy)}</strong>
                        {recommended && (
                          <span className="strategy-badge">
                            {t('Recommended')}
                          </span>
                        )}
                      </div>

                      <div className="strategy-metric">
                        <span>{t('Expected contribution')}</span>
                        <strong>{cash(strategy.expected_contribution_cny)}</strong>
                      </div>
                      <div className="strategy-bar">
                        <i style={{ width: contributionWidth + '%' }} />
                      </div>

                      <div className="strategy-metric">
                        <span>{t('Risk-adjusted score')}</span>
                        <strong>{cash(strategy.risk_adjusted_score)}</strong>
                      </div>
                      <div className="strategy-bar score-bar">
                        <i style={{ width: scoreWidth + '%' }} />
                      </div>

                      <div className="strategy-transfer">
                        {t('Transfer')}: {strategy.transfer_quantity}{' '}
                        {t('Normalized units')}
                      </div>
                    </div>
                  )
                })}
              </section>
            </article>
          )}
        </div>
      </section>

      {(!live || current) && (
        <Evidence
          live={live}
          item={
            current
              ? {
                  ...item,
                  strategy: decision,
                  evidence: current.graph,
                }
              : item
          }
          assumptions={assumptions}
        />
      )}
    </>
  )
}

export default function Lab({ cases }: { cases: CaseBundle[] }) {
  useEffect(() => {
    const section =
      location.hash.slice(1) ||
      location.pathname.replace(/^\/|\/$/g, '')

    if (['overview', 'decision-lab', 'evidence'].includes(section)) {
      document
        .getElementById(section)
        ?.scrollIntoView({ behavior: 'instant' })
    }
  }, [])

  const [live, setLive] = useState(false)
  const [id, switchTo] = useState('NM-001')

  const item = cases.find((c) => c.caseId === id) ?? cases[0]

  return (
    <Decision
      key={item.caseId}
      {...{ item, cases, switchTo, live, setLive }}
    />
  )
}
