#!/usr/bin/env node
/**
 * 校验「模板里用到的 Element Plus 组件 / 图标」是否都在 src/main.js 里注册。
 *
 * 背景：main.js 按需注册，漏加组件不会构建报错，只在运行时不渲染该组件。
 * 产品图片曾因此整块空白：<el-image> 没注册，图片地址是对的也显示不出来，
 * 控制台只有一行 "Failed to resolve component: el-image"。
 *
 * 用法：npm run check:components     （有缺失时退出码 1）
 */
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const SRC = new URL('../src/', import.meta.url).pathname
const MAIN = join(SRC, 'main.js')

// Vue 内置组件，全局可用，无需注册
const BUILTIN = new Set([
  'Component', 'Transition', 'TransitionGroup', 'KeepAlive', 'Teleport',
  'Suspense', 'Slot', 'Template', 'RouterView', 'RouterLink',
])

const main = readFileSync(MAIN, 'utf8')
const block = (re, label) => {
  const m = main.match(re)
  if (!m) {
    console.error(`无法解析 src/main.js 的 ${label}，请检查脚本或 main.js 结构`)
    process.exit(2)
  }
  return m[1]
}
const registeredEl = new Set(
  block(/const components = \[([\s\S]*?)\]/, 'components 数组').match(/\bEl[A-Za-z0-9]+\b/g) || [],
)
const registeredIcons = new Set(
  block(/const icons = \{([\s\S]*?)\}/, 'icons 映射').match(/\b[A-Z][A-Za-z0-9]+\b/g) || [],
)

const elCamel = tag => 'El' + tag.slice(3).split('-').map(p => p[0].toUpperCase() + p.slice(1)).join('')

function walk(dir) {
  return readdirSync(dir).flatMap(name => {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) return walk(full)
    return name.endsWith('.vue') ? [full] : []
  })
}

const missing = new Map() // 组件名 -> [位置]
const add = (name, where) => {
  if (!missing.has(name)) missing.set(name, [])
  missing.get(name).push(where)
}

for (const file of walk(SRC)) {
  const text = readFileSync(file, 'utf8')
  const tpl = text.match(/<template>([\s\S]*)<\/template>/)
  if (!tpl) continue
  const script = text.match(/<script[^>]*>([\s\S]*?)<\/script>/)?.[1] || ''
  const local = new Set([
    ...script.matchAll(/import\s+([A-Z][A-Za-z0-9]*)\s+from/g),
    ...script.matchAll(/import\s+\{[^}]*?\b([A-Z][A-Za-z0-9]*)\b[^}]*?\}\s+from/g),
  ].flatMap(m => m.slice(1)))
  const where = relative(SRC, file)
  for (const m of tpl[1].matchAll(/<(el-[a-z0-9-]+)/g)) {
    if (!registeredEl.has(elCamel(m[1]))) add(elCamel(m[1]), where)
  }
  for (const m of tpl[1].matchAll(/<([A-Z][A-Za-z0-9]*)[\s/>]/g)) {
    const tag = m[1]
    if (BUILTIN.has(tag) || local.has(tag) || registeredIcons.has(tag)) continue
    add(tag, where)
  }
}

if (missing.size === 0) {
  console.log(`✓ 模板组件/图标均已注册（组件 ${registeredEl.size} 个，图标 ${registeredIcons.size} 个）`)
  process.exit(0)
}

console.error('✗ src/main.js 缺少以下注册，对应组件/图标在页面上不会渲染：\n')
for (const [name, files] of [...missing].sort()) {
  const kind = name.startsWith('El') ? 'Element Plus 组件' : '图标或本地组件'
  console.error(`  ${name}  (${kind})  用于: ${[...new Set(files)].join(', ')}`)
}
const addEl = [...missing.keys()].filter(n => n.startsWith('El'))
if (addEl.length) console.error(`\n把 ${addEl.join(', ')} 补进 main.js 的 import 与 components 数组。`)
console.error('非 Element Plus 名字若是图标，补进 @element-plus/icons-vue 的导入和 icons 映射；若是本地组件，在页面里 import。')
process.exit(1)
