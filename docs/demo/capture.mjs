// Draws the real UI with the first answer recorded in evidence.json. It runs no models.
// Usage, with the frontend served by `npm --prefix frontend run dev` and Playwright available:
//   node docs/demo/capture.mjs docs/demo/ui.png
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'
const { chromium } = createRequire(import.meta.url)('playwright')

const evidence = JSON.parse(readFileSync(new URL('evidence.json', import.meta.url), 'utf8'))
const recorded = evidence.http_cases.find((item) => item.label === 'supported')
// The environment status was not recorded, so it stays out of the image.
const model = { downloaded: 'present', locality: 'local', residency: 'unknown', code: null }
const status = {
  ollama: { state: 'reachable', version: evidence.ollama_version, code: null },
  models: { llm: { name: recorded.response.models_used.llm, ...model },
    embedding: { name: recorded.response.models_used.embedding, ...model } },
  index: { state: 'catalog_validated', documents: evidence.mcp.list_documents.documents.length,
    semantic_compatibility: 'not_checked', code: null },
}
const json = (body) => ({ status: 200, contentType: 'application/json',
  headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify(body) })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: 2 })
await page.route('http://127.0.0.1:8000/status', (route) => route.fulfill(json(status)))
await page.route('http://127.0.0.1:8000/ask', (route) => route.request().method() === 'OPTIONS'
  ? route.fulfill({ status: 204, headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*' } })
  : route.fulfill(json(recorded.response)))
await page.goto('http://127.0.0.1:5173/')
await page.fill('#question', recorded.query)
await page.click('form button[type=submit]')
await page.waitForSelector('.answer-panel')
await page.mouse.move(0, 0)
await page.evaluate(() => { document.activeElement.blur(); scrollTo(0, 0) })
const top = (await page.locator('.question-panel').boundingBox()).y
const answer = await page.locator('.answer-panel').boundingBox()
await page.screenshot({ path: process.argv[2] ?? 'ui.png', fullPage: true,
  clip: { x: 0, y: top - 24, width: 1400, height: answer.y + answer.height - top + 48 } })
await browser.close()
