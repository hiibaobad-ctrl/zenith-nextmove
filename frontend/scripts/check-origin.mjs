// Read-only preflight. Run with the exact assigned site origin before uploading.
import assert from 'node:assert/strict'
import { loadEnv } from 'vite'
const origin = process.argv[2]
assert(
  origin && new URL(origin).origin === origin && origin.startsWith('https://'),
  'Supply an HTTPS origin without a trailing slash',
)
const api = loadEnv('production', process.cwd()).VITE_NEXTMOVE_API_URL
assert(api && new URL(api).protocol === 'https:')
for (const endpoint of ['simulate', 'evidence']) {
  const response = await fetch(api + '/api/' + endpoint, {
    method: 'OPTIONS',
    redirect: 'error',
    signal: AbortSignal.timeout(20000),
    headers: {
      Origin: origin,
      'Access-Control-Request-Method': 'POST',
      'Access-Control-Request-Headers': 'content-type',
    },
  })
  const allowed =
    response.ok &&
    response.headers.get('access-control-allow-origin') === origin &&
    /\bPOST\b/i.test(
      response.headers.get('access-control-allow-methods') || '',
    ) &&
    /\bcontent-type\b/i.test(
      response.headers.get('access-control-allow-headers') || '',
    )
  console.log(allowed ? 'PASS' : 'BLOCKED', origin, endpoint, response.status)
  if (!allowed) process.exitCode = 1
}
