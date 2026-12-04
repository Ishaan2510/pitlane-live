// Screenshots of The Grid, Standings and News over CDP (system Chrome, no Playwright).
// node frontend/scripts/shoot-season-grid.mjs http://localhost:3000 screenshots/season-grid [filter]
// Needs the dev server running and Chrome installed (CHROME_PATH overrides the Windows path).
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const [base = 'http://localhost:3100', out = 'shots', filter = ''] = process.argv.slice(2)
const CHROME = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const PORT = 9333
mkdirSync(out, { recursive: true })

const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, '--no-first-run',
  '--hide-scrollbars', `--user-data-dir=${join(process.env.TEMP || '.', 'pl-shoot-profile')}`, 'about:blank'], { stdio: 'ignore' })
const sleep = ms => new Promise(r => setTimeout(r, ms))

async function page() {
  for (let i = 0; i < 40; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' })
      return (await res.json()).webSocketDebuggerUrl
    } catch { await sleep(250) }
  }
  throw new Error('Chrome did not start')
}

const ws = new WebSocket(await page())
await new Promise(r => ws.addEventListener('open', r, { once: true }))
let id = 0
const waiting = new Map()
ws.addEventListener('message', e => {
  const msg = JSON.parse(e.data)
  if (msg.id && waiting.has(msg.id)) { waiting.get(msg.id)(msg); waiting.delete(msg.id) }
})
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const n = ++id
  waiting.set(n, m => (m.error ? reject(new Error(`${method}: ${m.error.message}`)) : resolve(m.result)))
  ws.send(JSON.stringify({ id: n, method, params }))
})
const evaluate = async expr => (await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })).result.value

await send('Page.enable')
await send('Network.enable')
await send('Runtime.enable')

async function setup(width, theme) {
  await send('Emulation.setDeviceMetricsOverride', { width, height: width < 768 ? 844 : 900, deviceScaleFactor: 1, mobile: width < 768 })
  await send('Network.setBlockedURLs', { urls: [] })
  await send('Page.navigate', { url: base + '/robots-blank' })
  await sleep(400)
  await evaluate(`localStorage.setItem('pitlane-theme', '${theme}'); sessionStorage.setItem('pitlane-intro-seen', '1'); true`)
}

async function open(path) {
  await send('Page.navigate', { url: base + path })
  for (let i = 0; i < 60; i++) {
    await sleep(250)
    const ready = await evaluate(`!!document.querySelector('.team-block, .drivers-grid .driver-card, table.table, .state-panel, .news .rows') && !document.querySelector('[aria-busy="true"]')`).catch(() => false)
    if (ready) break
  }
  await sleep(1200)   // page fade, chart sizing, deep-link scroll
}

async function shot(name) {
  const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true })
  writeFileSync(join(out, name + '.png'), Buffer.from(data, 'base64'))
  const width = await evaluate('[document.documentElement.scrollWidth, innerWidth]')
  console.log(name, width[0] > width[1] ? `PAGE OVERFLOW ${width}` : 'ok')
}

const CASES = [
  ['grid-2026-pairs', '/the-grid'],
  ['grid-2026-order', '/the-grid?view=order'],
  ['grid-2025-pairs', '/the-grid?season=2025'],
  ['grid-2025-order', '/the-grid?season=2025&view=order'],
  ['grid-2024-pairs', '/the-grid?season=2024'],
  ['grid-2024-order', '/the-grid?season=2024&view=order'],
  ['grid-expanded-HAM', '/the-grid?driver=HAM'],
  ['grid-deeplink-2025-mclaren-order', '/the-grid?season=2025&team=mclaren&view=order'],
  ['standings-drivers', '/standings'],
  ['standings-drivers-2024', '/standings?season=2024'],
  ['standings-constructors', '/standings/constructors'],
  ['standings-fan-league-empty', '/standings/fan-league'],
  ['standings-fan-league-error', '/standings/fan-league', ['*/api/leaderboard*']],
  ['news', '/news'],
  ['news-tech', '/news?cat=tech'],
  ['news-team-ferrari', '/news?team=ferrari'],
  ['news-error', '/news', ['*/api/news*']],
  ['grid-expanded-VER-headlines', '/the-grid?driver=VER'],
]

for (const width of [1440, 390, 360]) {
  for (const theme of ['dark', 'light']) {
    await setup(width, theme)
    for (const [name, path, blocked = []] of CASES) {
      if (filter && !name.includes(filter)) continue
      await send('Network.setBlockedURLs', { urls: blocked })
      await open(path)
      await shot(`${name}-${width}-${theme}`)
    }
    await send('Network.setBlockedURLs', { urls: [] })
    if (!filter || 'cached'.includes(filter)) {
      // A failed fetch: load once (keeps the last good copy), then block the files and reload
      await open('/the-grid')
      await send('Network.setBlockedURLs', { urls: ['*season.json*', '*career.json*'] })
      await open('/the-grid')
      await shot(`grid-cached-${width}-${theme}`)
      await open('/standings')
      await shot(`standings-cached-${width}-${theme}`)
    }
  }
}

ws.close()
chrome.kill()
process.exit(0)
