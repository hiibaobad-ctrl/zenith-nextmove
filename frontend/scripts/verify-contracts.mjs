import fs from 'node:fs'
import path from 'node:path'

const root = 'public/data/nextmove'

const files = [
  'demo_cases.json',
  'case_forecasts.json',
  'strategy_decisions.json',
  'counterfactuals.json',
  'evidence_graphs.json',
  'resolution_decisions.json',
]

const contracts = {}

for (const file of files) {
  const records = JSON.parse(
    fs.readFileSync(path.join(root, file), 'utf8')
  )

  if (!Array.isArray(records)) {
    throw new Error(`${file} is not an array`)
  }

  const ids = records.map(record => record.case_id)

  if (new Set(ids).size !== ids.length) {
    throw new Error(`${file} contains duplicate IDs`)
  }

  contracts[file] = ids.sort()

  console.log(`PASS ${file}: ${records.length} records`)
}

const reference = JSON.stringify(contracts[files[0]])

for (const file of files.slice(1)) {
  if (JSON.stringify(contracts[file]) !== reference) {
    throw new Error(`${file}: case IDs mismatch`)
  }
}

if (!contracts[files[0]].includes('NM-001')) {
  throw new Error('NM-001 missing')
}

console.log('\nALL CHECKS PASSED')
console.log('Cases:', contracts[files[0]].length)
console.log('NM-001: available')
