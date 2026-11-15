import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

async function moduleURL(name) {
  const { outputText, diagnostics } = ts.transpileModule(await readFile(new URL(`../src/${name}.ts`, import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2023 }, reportDiagnostics: true,
  })
  assert.deepEqual(diagnostics, [])
  let code = outputText
  for (const dependency of ['answerState', 'screenState']) {
    if (name === 'apiClient') code = code.replace(new RegExp(`from ['"]\\./${dependency}['"]`, 'g'), `from ${JSON.stringify(await moduleURL(dependency))}`)
  }
  return `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
}
const { API_ORIGIN, STATUS_LIMIT_BYTES, ANSWER_LIMIT_BYTES, projectStatus, loadStatus, ask } = await import(await moduleURL('apiClient'))
const model = () => ({ name: 'embeddinggemma:latest', downloaded: 'present', locality: 'local', residency: 'unknown', code: null })
const status = () => ({ ollama: { state: 'reachable', version: '0.40.13', code: null },
  models: { llm: { ...model(), name: 'qwen3:4b' }, embedding: model() },
  index: { state: 'catalog_validated', documents: 10, semantic_compatibility: 'not_checked', code: null } })
const answer = () => ({ status: 'insufficient_evidence', answer: 'I could not find enough information in the indexed documentation',
  sources: [], elapsed_ms: 1, models_used: { llm: 'qwen3:4b', embedding: 'embeddinggemma:latest' } })
const json = (value) => new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json; charset=utf-8' } })

test('validated metadata enables a request, never claims measured semantic compatibility', () => {
  const raw = status()
  assert.deepEqual(projectStatus(raw), { ollama: 'available', index: 'available', availability: { ready: true } })
  raw.models.llm.residency = 'resident'
  assert.throws(() => projectStatus(raw))
  const semantic = status(); semantic.index.semantic_compatibility = 'compatible'
  assert.throws(() => projectStatus(semantic))
})

for (const [name, mutate, ollama, index] of [
  ['unavailable Ollama', (s) => { s.ollama.state = 'unavailable' }, 'unavailable', 'available'],
  ['unknown Ollama', (s) => { s.ollama.state = 'unknown' }, 'error', 'available'],
  ['missing LLM', (s) => { s.models.llm.downloaded = 'missing'; s.models.llm.locality = 'unknown' }, 'missing-model', 'available'],
  ['missing embedding', (s) => { s.models.embedding.downloaded = 'missing' }, 'missing-model', 'available'],
  ['remote model', (s) => { s.models.llm.locality = 'remote' }, 'error', 'available'],
  ['unknown model', (s) => { s.models.embedding.locality = 'unknown' }, 'error', 'available'],
  ['unknown download', (s) => { s.models.embedding.downloaded = 'unknown' }, 'error', 'available'],
  ['empty index', (s) => { s.index.documents = 0 }, 'available', 'empty'],
  ['missing index', (s) => { s.index.state = 'missing'; s.index.documents = null }, 'available', 'missing'],
  ['busy index', (s) => { s.index.state = 'busy'; s.index.documents = null }, 'available', 'busy'],
  ['invalid index', (s) => { s.index.state = 'unavailable'; s.index.documents = null }, 'available', 'error'],
]) test(`metadata ${name} blocks submission without hiding independent components`, () => {
  const raw = status(); mutate(raw)
  const result = projectStatus(raw)
  assert.equal(result.ollama, ollama); assert.equal(result.index, index); assert.equal(result.availability.ready, false)
  assert.equal(JSON.stringify(result).includes('qwen3'), false)
})

for (const [name, mutate] of [
  ['missing models', (s) => { delete s.models }],
  ['nonobject index', (s) => { s.index = [] }],
  ['coerced count', (s) => { s.index.documents = '10' }],
  ['boolean count', (s) => { s.index.documents = true }],
  ['fraction count', (s) => { s.index.documents = 0.5 }],
  ['negative count', (s) => { s.index.documents = -1 }],
  ['unsafe count', (s) => { s.index.documents = 2 ** 53 }],
  ['missing count', (s) => { delete s.index.documents }],
  ['null validated count', (s) => { s.index.documents = null }],
  ['invalid download', (s) => { s.models.llm.downloaded = 'SECRET' }],
  ['invalid name', (s) => { s.models.llm.name = '\ud800' }],
  ['bad version', (s) => { s.ollama.version = {} }],
]) test(`status malformed ${name} rejects rather than coercing`, () => {
  const raw = status(); mutate(raw); assert.throws(() => projectStatus(raw), /Invalid API status/)
})

test('fixed URLs, exact raw query only, credentials/redirect/referrer/cache policy, no retries', async (t) => {
  const calls = []
  t.mock.method(globalThis, 'fetch', async (url, init) => { calls.push({ url, init }); return json(url.endsWith('/status') ? status() : answer()) })
  const controller = new AbortController()
  await loadStatus(controller.signal)
  const query = '  ¿Python? 🦉\n '
  assert.deepEqual(await ask(query), answer())
  assert.deepEqual(calls.map((c) => c.url), [API_ORIGIN + '/status', API_ORIGIN + '/ask'])
  for (const { init } of calls) {
    assert.equal(init.credentials, 'omit'); assert.equal(init.redirect, 'error')
    assert.equal(init.cache, 'no-store'); assert.equal(init.referrerPolicy, 'no-referrer')
    assert.equal(init.headers.Authorization, undefined)
  }
  assert.equal(calls[0].init.signal, controller.signal)
  assert.equal(calls[0].init.method, 'GET')
  assert.deepEqual(JSON.parse(calls[1].init.body), { query })
  assert.equal(calls[1].init.method, 'POST')
})

test('question errors reject before fetching', async (t) => {
  const call = t.mock.method(globalThis, 'fetch', () => { throw new Error('Must not fetch') })
  for (const value of ['', ' ', 'x'.repeat(2001), '\0', '\ud800']) await assert.rejects(ask(value), /Invalid question/)
  assert.equal(call.mock.callCount(), 0)
})

for (const code of [201, 202, 400, 403, 404, 409, 422, 500, 503]) test(`HTTP ${code} ignores arbitrary error payload and never retries`, async (t) => {
  let cancelled = false
  const body = new ReadableStream({ cancel() { cancelled = true } })
  const mock = t.mock.method(globalThis, 'fetch', async () => new Response(body, { status: code }))
  await assert.rejects(ask('Pregunta'), (e) => e.message === 'Local API request failed')
  assert.equal(mock.mock.callCount(), 1); assert.equal(cancelled, true)
})

test('transport errors, aborts and malformed replies never trigger retries or leak response body', async (t) => {
  const mock = t.mock.method(globalThis, 'fetch', async () => { throw new TypeError('SECRET_NETWORK') })
  await assert.rejects(ask('Pregunta'))
  assert.equal(mock.mock.callCount(), 1)
  mock.mock.mockImplementation(async () => json({ ...answer(), status: 'SECRET_INVALID' }))
  await assert.rejects(ask('Pregunta'), /Invalid answer/)
  mock.mock.mockImplementation(async () => new Response('SECRET_HTML', { headers: { 'Content-Type': 'text/html' } }))
  await assert.rejects(ask('Pregunta'), /Invalid API response/)
  mock.mock.mockImplementation(async () => new Response('{', { headers: { 'Content-Type': 'application/json' } }))
  await assert.rejects(ask('Pregunta'), SyntaxError)
  mock.mock.mockImplementation(async () => new Response(new Uint8Array([0xff]), { headers: { 'Content-Type': 'application/json' } }))
  await assert.rejects(ask('Pregunta'), TypeError)
})

for (const kind of ['status', 'answer']) test(`streamed ${kind} byte cap cannot be bypassed by absent/lying Content-Length`, async (t) => {
  const limit = kind === 'status' ? STATUS_LIMIT_BYTES : ANSWER_LIMIT_BYTES
  let cancelled = false
  t.mock.method(globalThis, 'fetch', async () => new Response(new ReadableStream({
    start(controller) { controller.enqueue(new Uint8Array(limit)); controller.enqueue(new Uint8Array([32])); },
    cancel() { cancelled = true },
  }), { headers: { 'Content-Type': 'application/json', 'Content-Length': '1' } }))
  await assert.rejects(kind === 'status' ? loadStatus(new AbortController().signal) : ask('Pregunta'), /exceeds UI limit/)
  assert.equal(cancelled, true)
})

test('exact byte cap accepted and UTF8 decoded strictly across split character boundaries', async (t) => {
  const value = answer(); value.answer = '🦉'
  const raw = new TextEncoder().encode(JSON.stringify(value))
  const mock = t.mock.method(globalThis, 'fetch', async () => new Response(new ReadableStream({
    start(controller) { for (const byte of raw) controller.enqueue(new Uint8Array([byte])); controller.close() },
  }), { headers: { 'Content-Type': 'application/json' } }))
  assert.equal((await ask('Pregunta')).answer, '🦉')
  const padded = JSON.stringify(status()).padEnd(STATUS_LIMIT_BYTES, ' ')
  mock.mock.mockImplementation(async () => new Response(padded, { headers: { 'Content-Type': 'application/json' } }))
  assert.equal((await loadStatus(new AbortController().signal)).availability.ready, true)
})

test('status AbortSignal cancels exactly one GET without retry', async (t) => {
  const call = t.mock.method(globalThis, 'fetch', (url, init) => new Promise((resolve, reject) => {
    assert.equal(url, API_ORIGIN + '/status')
    init.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')), { once: true })
  }))
  const controller = new AbortController()
  const pending = loadStatus(controller.signal)
  controller.abort()
  await assert.rejects(pending, { name: 'AbortError' })
  assert.equal(call.mock.callCount(), 1)
})

test('redirected or wrong-destination replies fail before reading', async (t) => {
  for (const flags of [{ redirected: true }, { url: 'https://evil.example/' }]) {
    const response = json(answer())
    for (const [key, value] of Object.entries(flags)) Object.defineProperty(response, key, { value })
    const mock = t.mock.method(globalThis, 'fetch', async () => response)
    await assert.rejects(ask('Pregunta'), /Local API request failed/)
    mock.mock.restore()
  }
})
