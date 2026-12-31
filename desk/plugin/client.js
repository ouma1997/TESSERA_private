// TESSERA Desk, browser half (plain JS, no build step, zero coupling to TESSERA core).

window.__ModuleLoader__.load({
  id: '@tessera/desk',
  factory: (require) => {
    const React = require('react')
    const { useDismissOnOutsidePointer } = require('@deepseek-ai/dsh-client-ui-primitives')
    const h = React.createElement
    const LOGO = 'api/tessera/logo.svg'
    const LANGUAGE = 'en-x-tessera'

    const WORDING = {
      conversation: {
        'hero.headline': 'TESSERA Research Desk',
        'hero.preview': 'Local',
        'placeholder.hero': 'Inspect traces, query skills, or run an analysis; / commands, @ files',
      },
    }

    const CSS = `
.ts-chip{display:inline-flex;align-items:center;gap:6px;min-height:28px;padding:3px 9px;border:0;
  border-radius:var(--dsw-radius-sm);background:none;color:var(--dsw-alias-label-secondary);font-size:12px;
  line-height:18px;cursor:pointer}
.ts-chip:hover,.ts-chip[aria-expanded=true]{background:var(--dsw-alias-fill-l1);color:var(--dsw-alias-label-primary)}
.ts-panel{position:absolute;top:calc(100% + 6px);left:0;z-index:100;box-sizing:border-box;width:580px;
  max-width:calc(100vw - 320px);max-height:min(640px,100vh - 120px);overflow:auto;padding:14px 16px;
  background:var(--dsw-alias-bg-layer-2);border:.5px solid var(--dsw-alias-border-l1);border-radius:var(--dsw-radius-md);
  box-shadow:var(--dsw-elevation-prominent);color:var(--dsw-alias-label-primary);font-size:12.5px;line-height:18px}
.ts-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px}
.ts-head h3{margin:0;font-size:14px}
.ts-group{margin-top:10px;padding-top:10px;border-top:.5px solid var(--dsw-alias-border-l1)}
.ts-gname{font-weight:600;font-size:12.5px;margin-bottom:5px}
.ts-links{display:flex;flex-wrap:wrap;gap:6px}
.ts-link,.ts-btn{display:inline-block;padding:2px 8px;border-radius:var(--dsw-radius-sm);font-size:11.5px;
  border:.5px solid var(--dsw-alias-border-l2);color:var(--dsw-alias-label-primary);text-decoration:none;
  background:none;cursor:pointer}
.ts-link:hover,.ts-btn:hover{background:var(--dsw-alias-fill-l1)}
.ts-link.primary{border-color:#0f766e;color:#0f766e;font-weight:600}
.ts-mem{margin-top:8px;padding:8px 10px;border-radius:var(--dsw-radius-sm);background:var(--dsw-alias-fill-l1)}
.ts-entry{margin-top:6px;padding-top:6px;border-top:.5px solid var(--dsw-alias-border-l1)}
.ts-entry:first-child{margin-top:0;padding-top:0;border-top:0}
.ts-sub{color:var(--dsw-alias-label-tertiary);font-size:11px}
`

    function Mark({ size = 22, className }) {
      return h('img', { src: LOGO, width: size, height: size, alt: 'TESSERA', className })
    }

    function Name() {
      return h('span', {
        style: { fontWeight: 600, fontSize: 15, letterSpacing: '0.02em', color: 'var(--dsw-alias-label-primary)' },
      }, 'TESSERA')
    }

    const Nothing = () => null
    const hide = (ctx, slot, id) => ctx.slots.inject(slot, () => ctx.slots.register({ name: slot, id, priority: -1 }, Nothing))

    function keepTitle() {
      const fix = () => {
        if (document.title.includes('DeepSeek Harness')) {
          document.title = document.title.replace('DeepSeek Harness', 'TESSERA Desk')
        }
      }
      const observer = new MutationObserver(fix)
      observer.observe(document.head, { subtree: true, childList: true, characterData: true })
      fix()
      return () => observer.disconnect()
    }

    function addStyle() {
      const style = document.createElement('style')
      style.textContent = CSS
      document.head.append(style)
      return () => style.remove()
    }

    function MemoryBox({ path }) {
      const [entries, setEntries] = React.useState(null)
      React.useEffect(() => {
        let alive = true
        fetch(`api/tessera/memory?p=${encodeURIComponent(path)}`)
          .then((r) => r.json())
          .then((res) => { if (alive) setEntries(res.ok ? (res.data.entries || []) : []) })
          .catch(() => { if (alive) setEntries([]) })
        return () => { alive = false }
      }, [path])
      if (entries === null) return h('div', { className: 'ts-mem ts-sub' }, 'Loading memory...')
      if (!entries.length) return h('div', { className: 'ts-mem ts-sub' }, 'No committed entries.')
      return h('div', { className: 'ts-mem' }, entries.map((e) => h('div', { key: e.id, className: 'ts-entry' },
        h('div', null, h('b', null, `${e.id} [${e.kind}] `), e.title),
        h('div', { className: 'ts-sub' },
          `agent=${e.author_agent} · trust=${Number(e.trust || 0).toFixed(2)} · n=${e.support_n ?? '-'} · status=${e.status}`),
        h('div', { style: { marginTop: 2 } }, e.summary))))
    }

    function RunsAction() {
      const [open, setOpen] = React.useState(false)
      const [groups, setGroups] = React.useState([])
      const [openMem, setOpenMem] = React.useState(null)
      const root = React.useRef(null)
      useDismissOnOutsidePointer(root, open, setOpen)

      const load = React.useCallback(() => {
        fetch('api/tessera/runs')
          .then((r) => (r.ok ? r.json() : null))
          .then((d) => { if (d && d.groups) setGroups(d.groups) })
          .catch(() => {})
      }, [])

      React.useEffect(() => { load() }, [load])

      const toggle = () => {
        if (!open) load()
        setOpen((v) => !v)
      }

      return h('div', { ref: root, style: { position: 'relative' } },
        h('button', { type: 'button', className: 'ts-chip', 'aria-expanded': open, onClick: toggle },
          h(Mark, { size: 14 }),
          h('span', null, `Traces & Memory (${groups.length})`)),
        open && h('div', { className: 'ts-panel', role: 'dialog' },
          h('div', { className: 'ts-head' },
            h('h3', null, 'Offline Run Traces & Memory'),
            h('button', { type: 'button', className: 'ts-btn', onClick: load }, 'Refresh')),
          !groups.length && h('div', { className: 'ts-sub' }, 'No traces found under runs/.'),
          groups.map((g) => h('div', { key: g.name, className: 'ts-group' },
            h('div', { className: 'ts-gname' }, g.name),
            h('div', { className: 'ts-links' },
              g.reports.map((r) => h('a', {
                key: r.path, className: 'ts-link primary', target: '_blank', rel: 'noreferrer',
                href: `api/tessera/file?p=${encodeURIComponent(r.path)}`,
              }, r.label)),
              g.traces.map((t) => h('a', {
                key: t.path, className: 'ts-link', target: '_blank', rel: 'noreferrer',
                href: `api/tessera/file?p=${encodeURIComponent(t.path)}`,
              }, t.label)),
              g.memory && h('button', {
                type: 'button', className: 'ts-btn',
                onClick: () => setOpenMem(openMem === g.memory.path ? null : g.memory.path),
              }, `memory (${g.memory.count})`)),
            g.memory && openMem === g.memory.path && h(MemoryBox, { path: g.memory.path })))))
    }

    return {
      inject: ['slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.addLanguage({ id: LANGUAGE, label: 'English (TESSERA)', fallback: 'en' }),
          'tessera: language')
        for (const [ns, entries] of Object.entries(WORDING)) {
          ctx.effect(() => ctx.locale.register(ns, LANGUAGE, entries), `tessera: ${ns} wording`)
        }
        ctx.effect(addStyle, 'tessera: style')
        ctx.slots.inject('sidebar.brand.mark', () => ctx.slots.inject('sidebar.brand.name', function* () {
          yield ctx.slots.register({ name: 'sidebar.brand.mark' }, Mark)
          yield ctx.slots.register({ name: 'sidebar.brand.name' }, Name)
        }))
        ctx.slots.inject('conversation.hero.brand.mark',
          () => ctx.slots.register({ name: 'conversation.hero.brand.mark' }, Mark))
        ctx.slots.inject('conversation.session.header.actions', () => ctx.slots.register({
          name: 'conversation.session.header.actions',
          id: 'tessera-runs',
          order: 5,
        }, RunsAction))
        ctx.effect(keepTitle, 'tessera: page title')
        hide(ctx, 'settings.onboarding', 'welcome-notice')
        hide(ctx, 'settings.onboarding', 'deepseek-official')
        hide(ctx, 'settings.general.item', 'language')
      },
    }
  },
})
