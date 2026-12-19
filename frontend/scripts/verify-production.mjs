import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { loadEnv } from 'vite'

const expected = 'https://nextmove-backend-production-4bbd6b85.up.railway.app'
const env = loadEnv('production', process.cwd())
assert.equal(
  env.VITE_NEXTMOVE_API_URL,
  expected,
  'Unexpected production API origin',
)
const read = (file) => readFileSync('dist/' + file)
const files = readdirSync('dist', {
  recursive: true,
  withFileTypes: true,
}).filter((f) => f.isFile())
assert(
  !files.some((f) => /^(\.|check\.html|missing\.html)|\.map$/.test(f.name)),
)
assert(
  !files.some((f) => f.name === '404.html'),
  'Root SPA fallback must be enabled',
)
assert(read('index.html').includes('/assets/'))
assert(read('_headers').includes('/assets/*'))
assert(
  readdirSync('dist/assets').some(
    (f) => f.endsWith('.js') && read('assets/' + f).includes(expected),
  ),
)
const path = 'data/nextmove/'
const manifest = JSON.parse(read(path + 'manifest.json'))
assert.equal(Object.keys(manifest).length, 6)
for (const [file, entry] of Object.entries(manifest)) {
  const data = read(path + file)
  assert.equal(
    createHash('sha256').update(data).digest('hex'),
    entry.sha256,
    file,
  )
  assert.equal(JSON.parse(data).length, 10)
}
const scenarios = JSON.parse(read(path + 'counterfactuals.json'))
assert.equal(scenarios.flatMap((c) => c.counterfactuals).length, 740)
for (const device of ['wide', 'phone']) {
  for (let i = 0; i < 5; i++)
    assert.equal(
      read('scene/' + device + i + '.webp').toString('ascii', 8, 12),
      'WEBP',
    )
}
console.log(
  'PASS production URL in bundle, headers, six contract hashes, 740 scenarios, ten scene stills',
)
