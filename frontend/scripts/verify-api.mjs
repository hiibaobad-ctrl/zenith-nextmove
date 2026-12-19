import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { loadEnv } from 'vite'
const host = (
  process.argv[2] || loadEnv('production', process.cwd()).VITE_NEXTMOVE_API_URL
)?.replace(/\/+$/, '')
assert.ok(host, 'Set VITE_NEXTMOVE_API_URL or pass a base URL')
const origin = 'http://127.0.0.1:4182'
async function request(path, body, code = 200) {
  const res = await fetch(host + path, {
    method: body ? 'POST' : 'GET',
    headers: {
      Origin: origin,
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body && JSON.stringify(body),
    signal: AbortSignal.timeout(30000),
  })
  if (res.status !== code)
    throw Error(
      path + ' ' + res.status + ' ' + (await res.text()).slice(0, 300),
    )
  assert.equal(res.headers.get('access-control-allow-origin'), origin)
  return path === '/docs' ? res.text() : res.json()
}
const h = await request('/api/health')
console.log(h)
assert.equal(h.status, 'healthy')
assert.equal(h.cases_available, 10)
assert.match(await request('/docs'), /SwaggerUIBundle/)
const spec = await request('/openapi.json')
console.log(
  Object.keys(spec.paths),
  spec.components.schemas.DecisionRequest.properties.transfer_minutes,
)
assert.equal((await request('/')).product, 'NEXTMOVE')
for (const o of [
  origin,
  'http://localhost:5173',
  'http://localhost:4182',
  'http://127.0.0.1:5173',
]) {
  const pre = await fetch(host + '/api/simulate', {
    method: 'OPTIONS',
    headers: {
      Origin: o,
      'Access-Control-Request-Method': 'POST',
      'Access-Control-Request-Headers': 'content-type',
    },
  })
  assert.equal(pre.headers.get('access-control-allow-origin'), o)
}
const data = JSON.parse(
  readFileSync('public/data/nextmove/strategy_decisions.json'),
)
assert.equal((await request('/api/cases')).total, 10)
for (const d of data) {
  const { case_id } = d
  assert.deepEqual(
    (await request('/api/cases/' + case_id)).decision.recommendation,
    d.recommendation,
  )
  const sim = await request('/api/simulate', { case_id })
  for (const [k, v] of Object.entries(d.recommendation)) {
    const got = sim.recommendation[k]
    assert.ok(
      typeof v === 'number' ? Math.abs(v - got) < 1e-9 : v === got,
      case_id + k + ' ' + got + ' vs ' + v,
    )
  }
  assert.ok(sim.verification.passed)
  console.log(case_id, 'verified')
}
for (const transfer_minutes of [73, 265, 300]) {
  const body = {
    case_id: 'NM-001',
    transfer_minutes,
    ...(transfer_minutes === 265
      ? {
          receiver_stock: 3,
          capacity: 14,
          risk_aversion: 0.4,
          allow_markdown: false,
        }
      : {}),
  }
  const d = await request('/api/simulate', body),
    g = await request('/api/evidence', body)
  assert.equal(d.assumptions.transfer_minutes, transfer_minutes)
  assert.ok(g.is_dag && g.traceable && d.verification.passed)
  assert.deepEqual(
    g.nodes.find((n) => n.id === 'decision').value,
    d.recommendation,
  )
  console.log(
    transfer_minutes,
    d.recommendation.strategy,
    d.recommendation.expected_contribution_cny,
    d.recommendation.expected_unsold,
    g.node_count,
    g.edge_count,
  )
  for (const path of ['/api/resolve', '/api/operational-resolution']) {
    const v = await request(path, body)
    assert.equal(v.assumptions.transfer_minutes, transfer_minutes)
    assert.ok(v.financial_values_simulated)
    console.log(path, v.resolution ?? v.selected)
  }
}
await request('/api/simulate', { delivery_minutes: 100 }, 422)
await request('/api/simulate', { transfer_minutes: 301 }, 422)
await request('/api/cases/NM-999', undefined, 404)
console.log('PASS')
