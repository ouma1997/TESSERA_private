// TESSERA Desk, host half (Node built-ins only, zero coupling to TESSERA Python code).
// Serves brand assets and read-only inspection of $TESSERA_ROOT/runs/* traces & memory stores.

import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { extname, join, relative, resolve, sep } from 'node:path'

const LOGO = readFileSync(new URL('./logo.svg', import.meta.url), 'utf8')
const ROOT = resolve(process.env.TESSERA_ROOT || '.')
const RUNS_DIR = resolve(ROOT, 'runs')

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.txt': 'text/plain; charset=utf-8',
  '.md': 'text/plain; charset=utf-8',
}

export const name = 'tessera-desk'

const json = (value, status = 200) => Response.json(value, {
  status,
  headers: { 'cache-control': 'no-store' },
})

function safeRunPath(relPath) {
  if (!relPath || relPath.includes('\0')) return null
  const full = resolve(RUNS_DIR, relPath)
  if (full !== RUNS_DIR && !full.startsWith(RUNS_DIR + sep)) return null
  return existsSync(full) ? full : null
}

function listRuns() {
  if (!existsSync(RUNS_DIR)) return []
  const groups = []
  for (const name of readdirSync(RUNS_DIR).sort().reverse()) {
    if (name === 'desk_workspace' || name.startsWith('.')) continue
    const dir = join(RUNS_DIR, name)
    let st
    try { st = statSync(dir) } catch { continue }
    if (!st.isDirectory()) continue

    const reports = []
    for (const f of ['comparison_report.html', 'ablation_report.html', 'trace_index.html']) {
      if (existsSync(join(dir, f))) reports.push({ label: f, path: `${name}/${f}` })
    }

    const traces = []
    if (existsSync(join(dir, 'trace.html'))) {
      traces.push({ label: name, path: `${name}/trace.html` })
    }
    for (const sub of readdirSync(dir).sort()) {
      const subDir = join(dir, sub)
      try {
        if (!statSync(subDir).isDirectory()) continue
      } catch { continue }
      if (existsSync(join(subDir, 'trace.html'))) {
        traces.push({ label: sub, path: `${name}/${sub}/trace.html` })
      }
    }

    let memory = null
    const memPath = join(dir, 'memory_store.json')
    if (existsSync(memPath)) {
      try {
        const parsed = JSON.parse(readFileSync(memPath, 'utf8'))
        memory = { path: `${name}/memory_store.json`, count: (parsed.entries || []).length }
      } catch {
        memory = { path: `${name}/memory_store.json`, count: 0 }
      }
    }

    if (reports.length || traces.length || memory) {
      groups.push({ name, reports, traces, memory })
    }
  }
  return groups
}

function route(ctx, path, fetch) {
  ctx.effect(() => ctx.connection.fetch.register({
    path: `/api/tessera/${path}`,
    methods: ['GET', 'HEAD'],
    requestBody: 'buffered',
    fetch,
  }), `tessera: /api/tessera/${path}`)
}

export function apply(ctx) {
  ctx.inject(['connection', 'webServer'], (ctx) => {
    ctx.effect(() => ctx.webServer.tapIndex((html) => html
      .replace(/<title>[^<]*<\/title>/, '<title>TESSERA Desk</title>')
      .replace(/\s*<link rel="(icon|manifest)"[^>]*>/g, '')
      .replace('</head>', '  <link rel="icon" type="image/svg+xml" href="./api/tessera/logo.svg" />\n  </head>')),
    'tessera: page title and icon')

    route(ctx, 'logo.svg', () => new Response(LOGO, {
      headers: { 'content-type': 'image/svg+xml', 'cache-control': 'max-age=3600' },
    }))

    route(ctx, 'runs', () => json({ runsRoot: RUNS_DIR, groups: listRuns() }))

    route(ctx, 'memory', (request) => {
      const p = new URL(request.url).searchParams.get('p')
      const full = safeRunPath(p)
      if (!full || !full.endsWith('.json')) return json({ ok: false, error: 'not found' }, 404)
      try {
        return json({ ok: true, data: JSON.parse(readFileSync(full, 'utf8')) })
      } catch (err) {
        return json({ ok: false, error: String(err) }, 500)
      }
    })

    route(ctx, 'file', (request) => {
      const p = new URL(request.url).searchParams.get('p')
      const full = safeRunPath(p)
      if (!full) return new Response('Not found', { status: 404 })
      const ext = extname(full).toLowerCase()
      const contentType = MIME[ext] || 'application/octet-stream'
      let body = readFileSync(full)
      // Rewrite relative href links inside trace_index.html / comparison_report.html so nested traces open via /api/tessera/file
      if (ext === '.html') {
        const baseDir = relative(RUNS_DIR, resolve(full, '..'))
        const text = body.toString('utf8').replace(
          /href="([^":#]+(?:\.html|\.png))"/g,
          (_m, rel) => `href="./file?p=${encodeURIComponent(join(baseDir, rel).replace(/\\/g, '/'))}"`,
        )
        return new Response(text, { headers: { 'content-type': contentType, 'cache-control': 'no-store' } })
      }
      return new Response(body, { headers: { 'content-type': contentType, 'cache-control': 'no-store' } })
    })
  })
}
