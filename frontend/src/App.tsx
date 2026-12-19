import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Network,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { loadCaseBundles } from './lib/caseData'
import type { CaseBundle } from './types/contracts'

type View = 'overview' | 'decision' | 'evidence' | 'resolution'

const tabs: { id: View; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'decision', label: 'Decision Lab' },
  { id: 'evidence', label: 'Evidence' },
  { id: 'resolution', label: 'Resolution' },
]

const money = (value: number) =>
  `¥${value.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`

const numeric = (value: number) =>
  value.toLocaleString('en-US', {
    maximumFractionDigits: 2,
  })

const words = (value: string) =>
  value.replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase())

function scenarioValue(variable: string, value: number | string) {
  if (typeof value === 'string') return value

  if (variable.includes('minute')) return `${value} min`
  if (variable.includes('cost')) return money(value)
  if (variable.includes('rate') || variable.includes('discount')) {
    return `${numeric(value * 100)}%`
  }

  return numeric(value)
}

function App() {
  const [cases, setCases] = useState<CaseBundle[]>([])
  const [selectedId, setSelectedId] = useState('NM-001')
  const [view, setView] = useState<View>('overview')
  const [scenarioIndex, setScenarioIndex] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    let active = true

    setLoading(true)
    setError('')

    loadCaseBundles()
      .then(data => {
        if (active) setCases(data)
      })
      .catch(reason => {
        if (active) {
          setError(
            reason instanceof Error
              ? reason.message
              : 'Unable to load NEXTMOVE data',
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [retry])

  const activeCase = cases.find(item => item.caseId === selectedId)

  const recommendation = activeCase?.strategy.recommendation
  const baseline = activeCase?.strategy.baseline
  const scenario = activeCase?.counterfactual.counterfactuals[scenarioIndex]

  const sourceObservation = activeCase?.historical.observations.find(
    item => item.store_id === activeCase.strategy.source_store,
  )

  const receiverObservation = activeCase?.historical.observations.find(
    item => item.store_id === activeCase.strategy.receiving_store,
  )

  const sourceForecast = activeCase?.forecast.stores.find(
    item => item.store_id === activeCase.strategy.source_store,
  )

  const receiverForecast = activeCase?.forecast.stores.find(
    item => item.store_id === activeCase.strategy.receiving_store,
  )

  const history = useMemo(() => {
    if (!activeCase) return []

    return activeCase.historical.hours.map((hour, index) => ({
      hour: `${String(hour).padStart(2, '0')}:00`,
      source: sourceObservation?.hourly_sales[index] ?? 0,
      receiver: receiverObservation?.hourly_sales[index] ?? 0,
    }))
  }, [activeCase, sourceObservation, receiverObservation])

  function changeCase(id: string) {
    setSelectedId(id)
    setScenarioIndex(0)
    setView('overview')
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home">
          <span className="brand-mark">N</span>
          <span>NEXTMOVE</span>
          <span className="brand-divider" />
          <span className="brand-subtitle">DECISION INTELLIGENCE</span>
        </a>

        <div className="topbar-right">
          <span className="online-indicator">
            <span />
            {loading ? 'LOADING' : error ? 'OFFLINE' : 'DATA CONNECTED'}
          </span>
          <span className="public-label">PUBLIC DEMO</span>
        </div>
      </header>

      <main className="workspace" id="home">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow light-eyebrow">
              <Sparkles size={13} />
              ZENITH / INTELLIGENT OPERATIONS
            </div>

            <h1>
              Better decisions.
              <br />
              <span>Clearer next moves.</span>
            </h1>

            <p>
              Turn operational uncertainty into informed action.
              Explore opportunities, challenge assumptions and
              understand the consequences before making a move.
            </p>

            <div className="hero-tags">
              <span>FORECASTING</span>
              <span>OPTIMIZATION</span>
              <span>ADAPTIVE DECISIONS</span>
            </div>
          </div>

          <div className="hero-visual" aria-hidden="true">
            <div className="orbit orbit-one" />
            <div className="orbit orbit-two" />
            <div className="orbit orbit-three" />
            <div className="orbit-center">
              <span>N</span>
            </div>
            <div className="orbit-node node-one" />
            <div className="orbit-node node-two" />
            <div className="orbit-node node-three" />
          </div>

          <div className="hero-bottom">
            <span>DECISION SYSTEM / 01</span>
            <span>FROM EVIDENCE TO ACTION</span>
          </div>
        </section>

        {loading && (
          <div className="state-panel">
            <RefreshCw className="spin" size={20} />
            <div>
              <strong>Preparing your decision workspace</strong>
              <p>Loading and validating all six intelligence contracts.</p>
            </div>
          </div>
        )}

        {error && (
          <div className="state-panel error-state">
            <AlertTriangle size={22} />
            <div>
              <strong>We couldn't load the decision data.</strong>
              <p>{error}</p>
              <button
                className="primary-button"
                onClick={() => setRetry(value => value + 1)}
              >
                Retry connection
              </button>
            </div>
          </div>
        )}

        {!loading && !error && activeCase && recommendation && baseline && (
          <>
            <section className="case-toolbar">
              <div>
                <div className="eyebrow">WORKSPACE / CASE SELECTION</div>
                <div className="case-heading">
                  <h2>{activeCase.caseId}</h2>
                  <span className="case-date">
                    {activeCase.historical.date}
                  </span>
                </div>
              </div>

              <label className="case-select-label">
                <span>SELECT A CASE</span>
                <select
                  value={selectedId}
                  onChange={event => changeCase(event.target.value)}
                >
                  {cases.map(item => (
                    <option key={item.caseId} value={item.caseId}>
                      {item.caseId} — Store {item.strategy.source_store} to{' '}
                      {item.strategy.receiving_store}
                    </option>
                  ))}
                </select>
              </label>
            </section>

            <nav className="view-tabs" aria-label="Decision workspace">
              {tabs.map(tab => (
                <button
                  key={tab.id}
                  className={view === tab.id ? 'view-tab active' : 'view-tab'}
                  onClick={() => setView(tab.id)}
                  aria-pressed={view === tab.id}
                >
                  {tab.label}
                  {view === tab.id && <span className="tab-indicator" />}
                </button>
              ))}
            </nav>

            {view === 'overview' && (
              <>
                <section className="section-intro">
                  <div>
                    <div className="eyebrow">THE OPPORTUNITY</div>
                    <h2>Understand the decision before you make it.</h2>
                    <p>
                      Explore a modeled inventory transfer between two
                      retail stores, using historical observations,
                      demand forecasts and alternative strategies.
                    </p>
                  </div>
                  <div className="review-chip">
                    <ShieldAlert size={15} />
                    Human review required
                  </div>
                </section>

                <section className="metric-grid">
                  <article className="metric-card featured-metric">
                    <span>RECOMMENDED TRANSFER</span>
                    <strong>{recommendation.transfer_quantity}</strong>
                    <small>Normalized quantity units</small>
                  </article>

                  <article className="metric-card">
                    <span>EXPECTED CONTRIBUTION</span>
                    <strong>{money(recommendation.expected_contribution_cny)}</strong>
                    <small>Simulated financial estimate</small>
                  </article>

                  <article className="metric-card">
                    <span>EXPECTED GAIN VS HOLD</span>
                    <strong className="green-text">
                      {money(recommendation.expected_gain_cny)}
                    </strong>
                    <small>Modeled incremental contribution</small>
                  </article>

                  <article className="metric-card">
                    <span>MAXIMUM MODELED REGRET</span>
                    <strong>{money(recommendation.maximum_regret_cny)}</strong>
                    <small>Risk measure, not realized loss</small>
                  </article>
                </section>

                <section className="two-column">
                  <article className="surface-card">
                    <div className="card-heading">
                      <div>
                        <div className="eyebrow">01 / RECOMMENDED ACTION</div>
                        <h3>{words(recommendation.strategy)}</h3>
                      </div>
                      <span className="status-tag">MODEL RECOMMENDATION</span>
                    </div>

                    <div className="store-flow">
                      <div className="store-block">
                        <span>SOURCE STORE</span>
                        <strong>{activeCase.strategy.source_store}</strong>
                        <small>
                          {activeCase.strategy.source_stock} modeled stock units
                        </small>
                      </div>

                      <div className="flow-arrow">
                        <ArrowRight size={24} />
                        <span>{recommendation.transfer_quantity} units</span>
                      </div>

                      <div className="store-block receiver-block">
                        <span>RECEIVING STORE</span>
                        <strong>{activeCase.strategy.receiving_store}</strong>
                        <small>
                          {activeCase.strategy.receiver_stock} modeled stock units
                        </small>
                      </div>
                    </div>

                    <div className="comparison-row">
                      <div>
                        <span>Hold baseline</span>
                        <strong>{money(baseline.expected_contribution_cny)}</strong>
                      </div>
                      <div>
                        <span>Recommended action</span>
                        <strong>{money(recommendation.expected_contribution_cny)}</strong>
                      </div>
                    </div>

                    <div className="notice warning-notice">
                      <AlertTriangle size={17} />
                      <div>
                        <strong>Operational verification is outstanding.</strong>
                        <p>
                          Historical inventory surplus and actual transfer
                          feasibility are not independently verified.
                        </p>
                      </div>
                    </div>
                  </article>

                  <article className="surface-card">
                    <div className="card-heading">
                      <div>
                        <div className="eyebrow">02 / DEMAND INTELLIGENCE</div>
                        <h3>Forecast evidence</h3>
                      </div>
                      <Activity size={19} className="muted-icon" />
                    </div>

                    {receiverForecast && (
                      <>
                        <div className="forecast-main">
                          <strong>{numeric(receiverForecast.forecast)}</strong>
                          <span>Receiving-store forecast</span>
                        </div>

                        <div className="range-track">
                          <div className="range-line" />
                          <div className="range-marker" />
                          <div className="range-labels">
                            <span>
                              Lower <b>{numeric(receiverForecast.lower)}</b>
                            </span>
                            <span>
                              Upper <b>{numeric(receiverForecast.upper)}</b>
                            </span>
                          </div>
                        </div>

                        <div className="forecast-details">
                          <div>
                            <span>Source forecast</span>
                            <strong>{sourceForecast ? numeric(sourceForecast.forecast) : '—'}</strong>
                          </div>
                          <div>
                            <span>Historical days</span>
                            <strong>{receiverForecast.historical_days}</strong>
                          </div>
                          <div>
                            <span>Calibration samples</span>
                            <strong>{receiverForecast.calibration_group_samples}</strong>
                          </div>
                          <div>
                            <span>Calibration source</span>
                            <strong>{words(receiverForecast.calibration_source)}</strong>
                          </div>
                        </div>
                      </>
                    )}

                    {receiverForecast?.evidence_limited && (
                      <div className="notice warning-notice">
                        <AlertTriangle size={17} />
                        <div>
                          <strong>Limited supporting evidence</strong>
                          <p>
                            Receiving-store demand uses fallback calibration.
                            Review before operational use.
                          </p>
                        </div>
                      </div>
                    )}
                  </article>
                </section>

                <section className="surface-card history-card">
                  <div className="card-heading">
                    <div>
                      <div className="eyebrow">03 / HISTORICAL OBSERVATIONS</div>
                      <h3>What happened in the stores?</h3>
                    </div>
                    <span className="subtle-label">
                      {activeCase.historical.dataset}
                    </span>
                  </div>

                  <div className="chart-legend">
                    <span><i className="legend-source" /> Source store</span>
                    <span><i className="legend-receiver" /> Receiving store</span>
                  </div>

                  <div className="history-chart">
                    {history.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={history}>
                          <CartesianGrid stroke="#E9EDF3" vertical={false} />
                          <XAxis
                            dataKey="hour"
                            tick={{ fill: '#8792A5', fontSize: 11 }}
                            axisLine={false}
                            tickLine={false}
                          />
                          <YAxis
                            tick={{ fill: '#8792A5', fontSize: 11 }}
                            axisLine={false}
                            tickLine={false}
                            width={35}
                          />
                          <Tooltip
                            contentStyle={{
                              borderRadius: 10,
                              border: '1px solid #E4E9F1',
                              fontSize: 12,
                            }}
                          />
                          <Line
                            type="monotone"
                            dataKey="source"
                            name="Source store"
                            stroke="#315C91"
                            strokeWidth={2.5}
                            dot={false}
                          />
                          <Line
                            type="monotone"
                            dataKey="receiver"
                            name="Receiving store"
                            stroke="#35A58B"
                            strokeWidth={2.5}
                            dot={false}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    ) : (
                      <p>No hourly observations available.</p>
                    )}
                  </div>
                </section>

                <section className="two-column">
                  <article className="surface-card compact-card">
                    <div className="eyebrow">MODEL COVERAGE</div>
                    <strong className="big-stat">
                      {activeCase.strategy.strategies_evaluated}
                    </strong>
                    <p>Feasible strategy evaluations recorded for this case.</p>
                  </article>

                  <article className="surface-card compact-card">
                    <div className="eyebrow">SCENARIO ANALYSIS</div>
                    <strong className="big-stat">
                      {activeCase.counterfactual.counterfactuals.length}
                    </strong>
                    <p>Precomputed counterfactual scenarios available to explore.</p>
                    <button
                      className="text-button"
                      onClick={() => setView('decision')}
                    >
                      Explore scenarios <ArrowRight size={15} />
                    </button>
                  </article>
                </section>
              </>
            )}

            {view === 'decision' && (
              <section className="view-content">
                <div className="section-intro">
                  <div>
                    <div className="eyebrow">INTERACTIVE EXPLORATION</div>
                    <h2>What changes when conditions change?</h2>
                    <p>
                      Explore the optimizer's precomputed alternative
                      conditions and see how the modeled decision responds.
                    </p>
                  </div>
                  <span className="status-tag">
                    {activeCase.counterfactual.counterfactuals.length} SCENARIOS
                  </span>
                </div>

                <article className="surface-card scenario-card">
                  <div className="eyebrow">CHOOSE A CONDITION</div>
                  <label className="scenario-select-label">
                    <span>Counterfactual scenario</span>
                    <select
                      value={scenarioIndex}
                      onChange={event => setScenarioIndex(Number(event.target.value))}
                    >
                      {activeCase.counterfactual.counterfactuals.map((item, index) => (
                        <option key={`${item.variable}-${index}`} value={index}>
                          {words(item.variable)} — {scenarioValue(item.variable, item.value)}
                        </option>
                      ))}
                    </select>
                  </label>

                  {scenario && (
                    <>
                      <div className="scenario-status">
                        {scenario.action_changed ? (
                          <span className="change-tag">ACTION CHANGED</span>
                        ) : (
                          <span className="stable-tag">ACTION UNCHANGED</span>
                        )}
                        {scenario.review_required && (
                          <span className="review-chip small-review">
                            <ShieldAlert size={13} /> Review required
                          </span>
                        )}
                      </div>

                      <div className="scenario-comparison">
                        <div>
                          <span>ORIGINAL ACTION</span>
                          <h3>{words(scenario.original_strategy)}</h3>
                          <strong>{scenario.original_quantity} units</strong>
                          <small>Original modeled quantity</small>
                        </div>

                        <div className="scenario-arrow">
                          <ArrowRight size={25} />
                        </div>

                        <div className="updated-scenario">
                          <span>UPDATED ACTION</span>
                          <h3>{words(scenario.updated_strategy)}</h3>
                          <strong>{scenario.updated_quantity} units</strong>
                          <small>Precomputed scenario result</small>
                        </div>
                      </div>

                      <div className="metric-grid scenario-metrics">
                        <article className="metric-card">
                          <span>EXPECTED CONTRIBUTION</span>
                          <strong>{money(scenario.expected_contribution_cny)}</strong>
                        </article>
                        <article className="metric-card">
                          <span>EXPECTED GAIN</span>
                          <strong>{money(scenario.expected_gain_cny)}</strong>
                        </article>
                        <article className="metric-card">
                          <span>MAXIMUM REGRET</span>
                          <strong>{money(scenario.max_regret_cny)}</strong>
                        </article>
                        <article className="metric-card">
                          <span>SIMULATIONS</span>
                          <strong>{numeric(scenario.simulations)}</strong>
                        </article>
                      </div>

                      <div className="notice info-notice">
                        <CheckCircle2 size={17} />
                        <div>
                          <strong>This is a stored counterfactual result.</strong>
                          <p>
                            Selecting a scenario retrieves Hiba's existing
                            simulation. Arbitrary conditions are not being
                            recalculated live by the AI engine.
                          </p>
                        </div>
                      </div>
                    </>
                  )}
                </article>

                <article className="surface-card">
                  <div className="eyebrow">STRATEGY ALTERNATIVES</div>
                  <h3>Compare the available actions</h3>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Strategy</th>
                          <th>Transfer</th>
                          <th>Contribution</th>
                          <th>Maximum regret</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeCase.strategy.alternatives.map((item, index) => (
                          <tr key={`${item.strategy}-${index}`}>
                            <td>{words(item.strategy)}</td>
                            <td>{item.transfer_quantity} units</td>
                            <td>{money(item.expected_contribution_cny)}</td>
                            <td>{money(item.maximum_regret_cny)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </article>
              </section>
            )}

            {view === 'evidence' && (
              <section className="view-content">
                <div className="section-intro">
                  <div>
                    <div className="eyebrow">TRANSPARENCY / PROVENANCE</div>
                    <h2>Trace the recommendation.</h2>
                    <p>
                      Inspect the evidence nodes and relationships
                      supplied by the intelligence engine.
                    </p>
                  </div>
                  <span className="status-tag">
                    {activeCase.evidence.traceable ? 'TRACEABLE' : 'NOT TRACEABLE'}
                  </span>
                </div>

                <section className="metric-grid">
                  <article className="metric-card">
                    <span>EVIDENCE NODES</span>
                    <strong>{activeCase.evidence.node_count}</strong>
                  </article>
                  <article className="metric-card">
                    <span>DIRECTED RELATIONSHIPS</span>
                    <strong>{activeCase.evidence.edge_count}</strong>
                  </article>
                  <article className="metric-card">
                    <span>GRAPH STRUCTURE</span>
                    <strong>{activeCase.evidence.is_dag ? 'DAG' : 'Other'}</strong>
                  </article>
                  <article className="metric-card">
                    <span>TRACEABILITY</span>
                    <strong>{activeCase.evidence.traceable ? 'Yes' : 'No'}</strong>
                  </article>
                </section>

                <article className="surface-card">
                  <div className="card-heading">
                    <div>
                      <div className="eyebrow">EVIDENCE GRAPH</div>
                      <h3>Evidence and verification records</h3>
                    </div>
                    <Network size={20} className="muted-icon"/>
                  </div>

                  <div className="evidence-grid">
                    {activeCase.evidence.nodes.map(node => (
                      <div className="evidence-node" key={node.id}>
                        <div className="node-top">
                          <span>{words(node.kind)}</span>
                          <span className="node-status">{words(node.status)}</span>
                        </div>
                        <strong>{node.label}</strong>
                        <small>{node.source}</small>
                        <code>{node.id}</code>
                      </div>
                    ))}
                  </div>
                </article>

                <article className="surface-card">
                  <div className="eyebrow">RELATIONSHIPS</div>
                  <h3>How evidence connects</h3>
                  <div className="edge-list">
                    {activeCase.evidence.edges.map(edge => {
                      const source = activeCase.evidence.nodes.find(
                        node => node.id === edge.source,
                      )
                      const target = activeCase.evidence.nodes.find(
                        node => node.id === edge.target,
                      )

                      return (
                        <div className="edge-item" key={edge.id}>
                          <span>{source?.label ?? edge.source}</span>
                          <ArrowRight size={16}/>
                          <span>{target?.label ?? edge.target}</span>
                        </div>
                      )
                    })}
                  </div>
                </article>
              </section>
            )}

            {view === 'resolution' && (
              <section className="view-content">
                <div className="section-intro">
                  <div>
                    <div className="eyebrow">ADAPTIVE DECISION-MAKING</div>
                    <h2>When should the business investigate further?</h2>
                    <p>
                      Sometimes the best next move is to obtain more
                      information before committing to an operational action.
                    </p>
                  </div>
                  <span className="status-tag">MODELED RESOLUTION</span>
                </div>

                <article className="surface-card resolution-highlight">
                  <div className="eyebrow">RECOMMENDED INVESTIGATION</div>
                  <h3>
                    {words(activeCase.resolution.recommended_investigation)}
                  </h3>
                  <p>
                    {activeCase.resolution.options.find(
                      option => option.id === activeCase.resolution.recommended_investigation,
                    )?.label ?? 'Review the available information options.'}
                  </p>

                  <div className="metric-grid">
                    <article className="metric-card">
                      <span>BEST MODELED NET VALUE</span>
                      <strong>{money(activeCase.resolution.best_net_value_cny)}</strong>
                    </article>
                    <article className="metric-card">
                      <span>EXPECTED VALUE OF PERFECT INFORMATION</span>
                      <strong>{money(activeCase.resolution.evpi_cny)}</strong>
                    </article>
                    <article className="metric-card">
                      <span>IMMEDIATE ACTION</span>
                      <strong>{activeCase.resolution.immediate_action.quantity} units</strong>
                    </article>
                    <article className="metric-card">
                      <span>RISK-ADJUSTED REFERENCE</span>
                      <strong>{activeCase.resolution.risk_adjusted_reference.transfer_quantity} units</strong>
                    </article>
                  </div>
                </article>

                <article className="surface-card">
                  <div className="eyebrow">INFORMATION OPTIONS</div>
                  <h3>Compare possible investigations</h3>

                  <div className="resolution-list">
                    {activeCase.resolution.options.map(option => (
                      <div className="resolution-option" key={option.id}>
                        <div className="resolution-option-main">
                          <span>{words(option.target)} / {option.id}</span>
                          <h4>{option.label}</h4>
                          <p>
                            {numeric(option.accuracy * 100)}% assumed signal accuracy
                            · {option.delay_minutes} minutes modeled delay
                          </p>
                        </div>

                        <div className="resolution-value">
                          <span>NET MODELED VALUE</span>
                          <strong>{money(option.net_value_cny)}</strong>
                          <small>Investigation cost: {money(option.cost_cny)}</small>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="notice warning-notice">
                    <AlertTriangle size={17}/>
                    <div>
                      <strong>These are modeled investigation assumptions.</strong>
                      <p>
                        Signal accuracy, investigation costs and delay
                        effects are assumed rather than independently
                        established operational measurements.
                      </p>
                    </div>
                  </div>
                </article>
              </section>
            )}

            <section className="trust-footer">
              <ShieldAlert size={18}/>
              <div>
                <strong>Understand the limits of this demonstration.</strong>
                <p>
                  Historical observations are retrospective. Forecasts,
                  counterfactuals and financial outcomes are model-based
                  estimates. Scenario weights, operational assumptions
                  and information-acquisition inputs require validation.
                  No recommendation should be treated as an executed
                  business action.
                </p>
              </div>
            </section>

            <footer className="app-footer">
              <span>NEXTMOVE / ZENITH</span>
              <span>INTELLIGENCE THAT EXPLAINS ITS DECISIONS.</span>
            </footer>
          </>
        )}
      </main>
    </div>
  )
}

export default App
