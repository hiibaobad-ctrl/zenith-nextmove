import type {
  CaseBundle,
  DemoCase,
  CaseForecast,
  StrategyDecision,
  CounterfactualSet,
  EvidenceGraph,
  ResolutionDecision,
} from '../types/contracts'

const ROOT = `${import.meta.env.BASE_URL}data/nextmove/`

async function readContract<T extends { case_id: string }>(
  filename: string,
): Promise<T[]> {
  const response = await fetch(`${ROOT}${filename}`)

  if (!response.ok) {
    throw new Error(`${filename}: HTTP ${response.status}`)
  }

  const data: unknown = await response.json()

  if (!Array.isArray(data)) {
    throw new Error(`${filename} must contain an array`)
  }

  const records = data as T[]
  const seen = new Set<string>()

  for (const record of records) {
    if (!record || typeof record.case_id !== 'string') {
      throw new Error(`Invalid record in ${filename}`)
    }

    if (seen.has(record.case_id)) {
      throw new Error(`Duplicate case ${record.case_id} in ${filename}`)
    }

    seen.add(record.case_id)
  }

  return records
}

function indexById<T extends { case_id: string }>(
  records: T[],
): Map<string, T> {
  return new Map(records.map(record => [record.case_id, record]))
}

async function loadAll(): Promise<CaseBundle[]> {
  const [
    historical,
    forecasts,
    strategies,
    counterfactuals,
    evidence,
    resolutions,
  ] = await Promise.all([
    readContract<DemoCase>('demo_cases.json'),
    readContract<CaseForecast>('case_forecasts.json'),
    readContract<StrategyDecision>('strategy_decisions.json'),
    readContract<CounterfactualSet>('counterfactuals.json'),
    readContract<EvidenceGraph>('evidence_graphs.json'),
    readContract<ResolutionDecision>('resolution_decisions.json'),
  ])

  const maps = {
    historical: indexById(historical),
    forecast: indexById(forecasts),
    strategy: indexById(strategies),
    counterfactual: indexById(counterfactuals),
    evidence: indexById(evidence),
    resolution: indexById(resolutions),
  }

  const ids = [...maps.historical.keys()].sort()

  if (ids.length !== 10) {
    throw new Error(`Expected 10 cases, received ${ids.length}`)
  }

  for (const [name, map] of Object.entries(maps)) {
    const otherIds = [...map.keys()].sort()

    if (
      ids.length !== otherIds.length ||
      ids.some((id, index) => id !== otherIds[index])
    ) {
      throw new Error(`Case ID mismatch in ${name}`)
    }
  }

  return ids.map(caseId => {
    const h = maps.historical.get(caseId)!
    const f = maps.forecast.get(caseId)!
    const s = maps.strategy.get(caseId)!
    const c = maps.counterfactual.get(caseId)!
    const e = maps.evidence.get(caseId)!
    const r = maps.resolution.get(caseId)!

    if (
      !Array.isArray(h.observations) ||
      !Array.isArray(f.stores) ||
      !s.recommendation ||
      !Array.isArray(c.counterfactuals) ||
      !Array.isArray(e.nodes) ||
      !Array.isArray(e.edges) ||
      !Array.isArray(r.options)
    ) {
      throw new Error(`Invalid nested data in ${caseId}`)
    }

    return {
      caseId,
      historical: h,
      forecast: f,
      strategy: s,
      counterfactual: c,
      evidence: e,
      resolution: r,
    }
  })
}

let cached: Promise<CaseBundle[]> | undefined

export function loadCaseBundles(): Promise<CaseBundle[]> {
  if (!cached) {
    cached = loadAll().catch(error => {
      cached = undefined
      throw error
    })
  }

  return cached
}
