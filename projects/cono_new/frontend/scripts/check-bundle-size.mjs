import { gzipSync } from 'node:zlib'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'

const LIMIT_KB = 750
const assetsDir = 'dist/assets'

function walk(dir) {
  return readdirSync(dir).flatMap(name => {
    const path = join(dir, name)
    return statSync(path).isDirectory() ? walk(path) : [path]
  })
}

let total = 0
for (const file of walk(assetsDir)) {
  if (file.endsWith('.js')) total += gzipSync(readFileSync(file)).length
}

const totalKb = Math.round(total / 1024)
if (totalKb > LIMIT_KB) {
  console.error(`JS gzip 体积 ${totalKb} KB 超过上限 ${LIMIT_KB} KB`)
  process.exit(1)
}
console.log(`JS gzip 体积 ${totalKb} KB（上限 ${LIMIT_KB} KB）`)
