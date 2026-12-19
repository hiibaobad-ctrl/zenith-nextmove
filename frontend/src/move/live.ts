import type {
  CaseBundle,
  StrategyDecision,
  EvidenceGraph,
  StrategyResult,
} from '../types/contracts'
export const apiUrl = import.meta.env.VITE_NEXTMOVE_API_URL?.trim().replace(
  /\/+$/,
  '',
)
// DecisionRequest forbids extra keys. Keep normalized conversion and demand weights server-side.
export const fields = [
  ['capacity', 'Capacity', 100, true],
  ['source_stock', 'Source stock', 10000, true],
  ['receiver_stock', 'Receiver stock', 10000, true],
  ['source_stock_multiplier', 'Source stock multiplier', 5, false],
  ['source_reserve', 'Reserve', 10000, true],
  ['selling_price', 'Selling price', 10000, false],
  ['fixed_transfer_cost', 'Fixed cost', 10000, false],
  ['variable_transfer_cost', 'Variable cost', 1000, false],
  ['disposal_cost', 'Disposal cost', 1000, false],
  ['risk_aversion', 'Risk aversion', 1, false],
  ['markdown_elasticity', 'Markdown elasticity', 5, false],
] as const
type Field = (typeof fields)[number][0]
export type Inputs = Record<Field, string> & {
  transfer_minutes: number
  allow_markdown: boolean
}
export function defaults(item: CaseBundle): Inputs {
  const a = item.strategy.assumptions
  return {
    ...(Object.fromEntries(
      fields.map(([k]) => [k, String(a[k] ?? '')]),
    ) as Record<Field, string>),
    transfer_minutes: a.transfer_minutes,
    allow_markdown: a.discounts.some((d) => d > 0),
  }
}
export function payload(case_id: string, input: Inputs) {
  const body: Record<string, number | string | null | boolean> = {
    case_id,
    transfer_minutes: input.transfer_minutes,
    allow_markdown: input.allow_markdown,
  }
  for (const [key, , max, int] of fields) {
    // An explicit stock count supersedes the multiplier.
    if (key === 'source_stock_multiplier' && input.source_stock !== '') continue
    const raw = input[key],
      v = Number(raw)
    if (key === 'source_stock' && raw === '') {
      body[key] = null
      continue
    }
    if (
      !raw ||
      !Number.isFinite(v) ||
      v < 0 ||
      v > max ||
      (int && !Number.isInteger(v)) ||
      (key === 'selling_price' && v === 0)
    )
      return null
    body[key] = v
  }
  return JSON.stringify(body)
}
export type LiveResult = { decision: StrategyDecision; graph: EvidenceGraph }
export async function simulate(
  item: CaseBundle,
  body: string,
  signal: AbortSignal,
): Promise<LiveResult> {
  async function post(path: string) {
    const res = await fetch(apiUrl + '/api/' + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      signal,
    })
    if (!res.ok) throw new Error('HTTP ' + res.status)
    return res.json()
  }
  const [decision, graph] = await Promise.all([
    post('simulate'),
    post('evidence'),
  ])
  const r: StrategyResult = decision.recommendation
  const evidence = graph.nodes.find(
    (n: { id: string }) => n.id === 'decision',
  )?.value
  const matches = Object.entries(JSON.parse(body)).every(
    ([k, v]) =>
      k === 'case_id' ||
      (k === 'allow_markdown'
        ? decision.assumptions.discounts.some((d: number) => d > 0) === v
        : decision.assumptions[k] === v),
  )
  if (
    !matches ||
    decision.case_id !== item.caseId ||
    decision.source_store !== item.strategy.source_store ||
    decision.receiving_store !== item.strategy.receiving_store ||
    decision.decision_mode !== 'live_optimization' ||
    !decision.verification?.passed ||
    !decision.financial_values_simulated ||
    graph.case_id !== item.caseId ||
    graph.mode !== 'live_decision_evidence' ||
    !graph.traceable ||
    !graph.is_dag ||
    graph.edges.length !== graph.edge_count ||
    graph.nodes.length !== graph.node_count ||
    !Array.isArray(decision.alternatives) ||
    !Array.isArray(decision.scenarios) ||
    !Object.keys(item.strategy.recommendation).every((k) => {
      const key = k as keyof StrategyResult
      return (
        (key === 'strategy'
          ? typeof r[key] === 'string'
          : Number.isFinite(r[key])) && r[key] === evidence?.[key]
      )
    })
  )
    throw new Error('Inconsistent decision or evidence')
  return { decision, graph }
}
