// Real Chromium interaction; API fetch blocked, synthetic handlers, no Ollama or persistent profile.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test } from 'node:test'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const delay = (ms) => new Promise((yes) => setTimeout(yes, ms))

function launch(command, args, pattern) {
  const child = spawn(command, args, { cwd: root, detached: true, stdio: ['ignore', 'pipe', 'pipe'] })
  let output = ''
  const ready = new Promise((yes, no) => {
    const timer = setTimeout(() => no(new Error(`Server startup timed out: ${output}`)), 15000)
    function consume(data) {
      output += data.toString()
      const match = output.match(pattern)
      if (match) { clearTimeout(timer); yes(match[0]) }
    }
    child.stdout.on('data', consume)
    child.stderr.on('data', consume)
    child.on('error', (error) => { clearTimeout(timer); no(error) })
    child.on('exit', () => { clearTimeout(timer); no(new Error(`Server exited: ${output}`)) })
  })
  return { child, ready }
}

async function stop(child) {
  if (!child?.pid || child.exitCode !== null) return
  try { process.kill(-child.pid, 'SIGTERM') } catch { /* Already stopped. */ }
  for (let i = 0; i < 50 && child.exitCode === null; i++) await delay(20)
  if (child.exitCode === null) {
    try { process.kill(-child.pid, 'SIGKILL') } catch { /* Already stopped. */ }
    await new Promise((yes) => child.once('exit', yes))
  }
}

async function connect(url) {
  const ws = new WebSocket(url)
  await new Promise((yes, no) => {
    ws.addEventListener('open', yes, { once: true })
    ws.addEventListener('error', no, { once: true })
  })
  let next = 0
  const pending = new Map()
  const events = []
  ws.addEventListener('message', ({ data }) => {
    const message = JSON.parse(data)
    if (!message.id) { events.push(message); return }
    const call = pending.get(message.id)
    if (!call) return
    pending.delete(message.id)
    clearTimeout(call.timer)
    if (message.error) call.no(new Error(JSON.stringify(message.error)))
    else call.yes(message.result)
  })
  function send(method, params = {}, sessionId) {
    return new Promise((yes, no) => {
      const id = ++next
      const timer = setTimeout(() => { pending.delete(id); no(new Error(`CDP timed out: ${method}`)) }, 8000)
      pending.set(id, { yes, no, timer })
      ws.send(JSON.stringify({ id, method, params, sessionId }))
    })
  }
  return { send, events, close: () => ws.close() }
}

test('06.1/06.2 browser screen, answers and source safety (synthetic handlers, not API)', { timeout: 60000 }, async (t) => {
  assert.equal(typeof WebSocket, 'function', 'Browser checks require a Node runtime with global WebSocket (Node 22.13+).')
  const executable = process.env.CHROMIUM_BIN ||
    ['/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'].find(existsSync)
  assert.ok(executable && existsSync(executable), 'Set CHROMIUM_BIN to an existing Chromium executable; no downloads are performed.')
  const profile = await mkdtemp(join(tmpdir(), 'docvernia-screen-'))
  let vite, browser, cdp
  try {
    vite = launch(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '0'], /http:\/\/127\.0\.0\.1:\d+\//)
    const origin = (await vite.ready).replace(/\/$/, '')
    browser = launch(executable, ['--headless', '--no-sandbox', '--disable-dev-shm-usage', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--no-first-run', '--no-default-browser-check', '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], /ws:\/\/127\.0\.0\.1:\d+\/devtools\/browser\/[\w-]+/)
    cdp = await connect(await browser.ready)
    const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' })
    const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true })
    const send = (method, params) => cdp.send(method, params, sessionId)
    await send('Page.enable')
    await send('Runtime.enable')
    await send('Network.enable')
    await send('Page.bringToFront')
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.unexpectedFetches = []; window.fetch = (...args) => { window.unexpectedFetches.push(String(args[0])); throw new Error('No fetch in 06.1'); };` })
    async function evaluate(expression) {
      const response = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
      assert.ok(!response.exceptionDetails, JSON.stringify(response.exceptionDetails))
      return response.result.value
    }
    async function until(expression) {
      const deadline = Date.now() + 8000
      while (Date.now() < deadline) {
        if (await evaluate(expression)) return
        await delay(25)
      }
      throw new Error(`DOM condition timed out: ${expression}`)
    }
    let navigation = 0
    async function navigate(fixture = true) {
      const url = `${origin}/${fixture ? 'tests/screen.html' : ''}?case=${++navigation}`
      await send('Page.navigate', { url })
      await until(`location.href === ${JSON.stringify(url)} && Boolean(document.querySelector('textarea')) ${fixture ? '&& Boolean(window.screenFixture)' : ''}`)
    }
    async function key(key, code, virtual, modifiers = 0) {
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode: virtual, modifiers,
        ...(key === 'Enter' ? { text: '\r', unmodifiedText: '\r' } : key === ' ' ? { text: ' ', unmodifiedText: ' ' } : {}),
      })
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: virtual, modifiers })
    }
    const tab = () => key('Tab', 'Tab', 9)
    const enter = () => key('Enter', 'Enter', 13)

    await t.test('connected root checks only status and remains editable when API is unavailable', async () => {
      await navigate(false)
      await until('document.body.innerText.includes("No se pudo consultar la API local")')
      assert.match(await evaluate('document.body.innerText'), /Docvernia/)
      assert.equal(await evaluate('document.querySelectorAll("button").length'), 2)
      assert.equal(await evaluate('document.querySelector("form button").disabled'), true)
      assert.equal(await evaluate('document.querySelector("textarea").disabled'), false)
      assert.equal(await evaluate('window.screenFixture === undefined'), true)
      const calls = await evaluate('window.unexpectedFetches')
      assert.ok(calls.length > 0)
      assert.ok(calls.every((url) => url === 'http://127.0.0.1:8000/status'))
    })

    await t.test('all dependency states visible; unknown, absent and empty are distinct', async () => {
      await navigate()
      for (const [ollama, index, text, modelText] of [
        ['unknown', 'unknown', 'Sin comprobar', 'Sin comprobar'],
        ['checking', 'checking', 'Comprobando', 'Comprobando'],
        ['unavailable', 'missing', 'Índice ausente', 'No disponible'],
        ['missing-model', 'empty', 'Índice vacío', 'Falta un modelo'],
        ['error', 'error', 'Error de índice', 'Error de estado'],
      ]) {
        await evaluate(`window.screenFixture.configure({ollama:${JSON.stringify(ollama)},index:${JSON.stringify(index)},availability:{ready:true}})`)
        await until(`document.body.innerText.includes(${JSON.stringify(text)})`)
        assert.match(await evaluate('document.querySelector(".status-card").innerText'), new RegExp(modelText))
        assert.equal(await evaluate('document.querySelector("button").disabled'), true)
      }
    })

    await t.test('keyboard skip link, multiline Enter, submit and pending disable, no double submission', async () => {
      await navigate()
      await tab()
      assert.equal(await evaluate('document.activeElement.className'), 'skip-link')
      await enter()
      assert.equal(await evaluate('document.activeElement.id'), 'question')
      assert.equal(await evaluate('getComputedStyle(document.activeElement).outlineStyle'), 'solid')
      await send('Input.insertText', { text: ' ¿Cómo instalar? 🦉' })
      await enter()
      await send('Input.insertText', { text: 'Segunda línea ' })
      const original = await evaluate('document.querySelector("textarea").value')
      assert.match(original, /\n/)
      await tab()
      assert.equal(await evaluate('document.activeElement.tagName'), 'BUTTON')
      await enter()
      await until('document.querySelector("form").getAttribute("aria-busy") === "true"')
      assert.equal(await evaluate('document.querySelector("button").disabled && document.querySelector("textarea").disabled'), true)
      assert.match(await evaluate('document.querySelector("[role=status]").textContent'), /Consulta en curso/)
      await evaluate('document.querySelector("form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}))')
      assert.deepEqual(await evaluate('window.screenFixture.questions'), [original])
      await evaluate('window.screenFixture.resolve()')
      await until('!document.querySelector("button").disabled')
      assert.equal(await evaluate('document.querySelector("textarea").value'), original)
      assert.equal(await evaluate('document.activeElement.tagName'), 'BUTTON')
      assert.equal(await evaluate('document.body.innerText.includes("respuesta generada")'), false)
    })

    await t.test('same-tick duplicate events, rejected request privacy, preserved query and retry', async () => {
      await navigate()
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: 'Pregunta conservada' })
      await evaluate('for(let i=0;i<2;i++) document.querySelector("form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}))')
      await until('window.screenFixture.questions.length === 1')
      await evaluate('window.screenFixture.reject()')
      await until('document.querySelector("[role=alert]").textContent.includes("puedes reintentarlo")')
      assert.equal(await evaluate('document.querySelector("textarea").value'), 'Pregunta conservada')
      assert.equal(await evaluate('document.body.innerText.includes("SECRET_PROVIDER")'), false)
      assert.equal(await evaluate('document.querySelectorAll("img").length'), 0)
      assert.equal(await evaluate('document.querySelector("button").disabled'), false)
      await evaluate('window.screenFixture.syncFailure = true; document.querySelector("form").requestSubmit()')
      await until('window.screenFixture.questions.length === 2 && !document.querySelector("button").disabled')
      assert.equal(await evaluate('document.body.innerText.includes("SECRET_SYNC_FAILURE")'), false)
      await evaluate('window.screenFixture.syncFailure = false; document.querySelector("form").requestSubmit()')
      await until('window.screenFixture.questions.length === 3 && document.querySelector("button").disabled')
      await evaluate('window.screenFixture.resolve()')
      await until('!document.querySelector("button").disabled')
    })

    await t.test('navigating away while pending does not steal keyboard focus', async () => {
      await navigate()
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: 'Consulta' })
      await tab()
      await enter()
      await until('document.querySelector("textarea").disabled')
      for (let i = 0; i < 3; i++) {
        await tab()
        if (await evaluate('document.activeElement.className === "skip-link"')) break
      }
      assert.equal(await evaluate('document.activeElement.className'), 'skip-link')
      await evaluate('window.screenFixture.resolve()')
      await until('!document.querySelector("button").disabled')
      assert.equal(await evaluate('document.activeElement.className'), 'skip-link')
    })

    await t.test('code-point limits are visible and reject invalid submission before handler', async () => {
      await navigate()
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: 'a'.repeat(2001) })
      await until('document.querySelector("textarea").getAttribute("aria-invalid") === "true"')
      assert.match(await evaluate('document.querySelector("#question-count").textContent'), /2001 \/ 2000/)
      assert.equal(await evaluate('document.querySelector("button").disabled'), true)
      await evaluate('document.querySelector("form").requestSubmit()')
      assert.deepEqual(await evaluate('window.screenFixture.questions'), [])
      await navigate()
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: '🦉'.repeat(2000) })
      await until('!document.querySelector("button").disabled')
      assert.match(await evaluate('document.querySelector("#question-count").textContent'), /2000 \/ 2000/)
      assert.equal(await evaluate('document.querySelector("textarea").value.length'), 4000)
    })

    await t.test('dependency changes do not release an in-flight request or clear its question', async () => {
      await navigate()
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: 'Pregunta durante cambio' })
      await tab()
      await key(' ', 'Space', 32)
      await until('document.querySelector("textarea").disabled')
      await evaluate('window.screenFixture.configure({ollama:"unavailable",index:"empty",availability:{ready:false,reason:"Servicio no disponible"}})')
      await until('document.body.innerText.includes("Servicio no disponible")')
      assert.equal(await evaluate('document.querySelector("textarea").disabled && document.querySelector("button").disabled'), true)
      await evaluate('window.screenFixture.resolve()')
      await until('!document.querySelector("textarea").disabled')
      assert.equal(await evaluate('document.querySelector("button").disabled'), true)
      assert.equal(await evaluate('document.querySelector("textarea").value'), 'Pregunta durante cambio')
      assert.equal(await evaluate('window.screenFixture.questions.length'), 1)
    })

    await t.test('operational gate and missing handler never allow requests despite present models/catalog', async () => {
      await navigate()
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: 'Pregunta' })
      await evaluate('window.screenFixture.configure({ollama:"available",index:"available",availability:{ready:false,reason:"Conexión bloqueada"}})')
      await until('document.body.innerText.includes("Conexión bloqueada")')
      assert.equal(await evaluate('document.querySelector("button").disabled'), true)
      await evaluate('window.screenFixture.configure({ollama:"available",index:"available",availability:{ready:true}},false)')
      await until('document.body.innerText.includes("Interfaz sin conexión")')
      assert.equal(await evaluate('document.querySelector("button").disabled'), true)
      assert.deepEqual(await evaluate('window.screenFixture.questions'), [])
    })

    const source = (hex, start, text = 'Fragmento original\\r\\n🦉') => ({
      chunk_id: `chk_${hex.repeat(64)}`, document_id: `doc_${'d'.repeat(64)}`,
      path: 'guía/instalación.md', heading: 'Requisitos', start_line: start, end_line: start + 2,
      text, score: 0.7,
    })
    const answer = (markdown = '**Respuesta** con `código`.') => ({
      status: 'answered', answer: markdown, sources: [source('a', 3), source('b', 20, 'Segundo fragmento diferente')],
      elapsed_ms: 42, models_used: { llm: 'qwen3:4b', embedding: 'embeddinggemma:latest' },
    })
    async function submitAnswer(value) {
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: ' ¿Requisitos? 🦉 ' })
      await evaluate('document.querySelector("form").requestSubmit()')
      await until('document.querySelector("textarea").disabled')
      await evaluate(`window.screenFixture.resolve(${JSON.stringify(value)})`)
      await until('!document.querySelector("textarea").disabled')
    }

    await t.test('06.2 numbered chunks with duplicate path open CORRECT raw snippets by keyboard', async () => {
      await navigate()
      const value = answer()
      await submitAnswer(value)
      assert.equal(await evaluate('document.querySelector(".answer-markdown strong").textContent'), 'Respuesta')
      assert.equal(await evaluate('document.querySelectorAll(".sources summary").length'), 2)
      assert.deepEqual(await evaluate('Array.from(document.querySelectorAll(".sources summary"),s=>s.textContent.trim())'), [
        '[1] guía/instalación.md · Requisitos · Líneas 3–5',
        '[2] guía/instalación.md · Requisitos · Líneas 20–22',
      ])
      await evaluate('document.querySelectorAll(".sources summary")[1].focus()')
      await enter()
      await until('document.querySelectorAll(".sources details")[1].open')
      assert.equal(await evaluate('document.querySelectorAll(".sources details")[0].open'), false)
      assert.equal(await evaluate('document.querySelectorAll(".source-snippet")[1].textContent'), value.sources[1].text)
      assert.equal(await evaluate('document.activeElement.tagName'), 'SUMMARY')
      await key('Tab', 'Tab', 9, 8)
      await enter()
      assert.equal(await evaluate('document.querySelectorAll(".sources details")[0].open'), true)
      assert.equal(await evaluate('document.querySelectorAll(".source-snippet")[0].textContent'), value.sources[0].text)
      assert.equal(await evaluate('document.querySelector(".sources").querySelectorAll("a").length'), 0)
      assert.equal(await evaluate('document.querySelector("textarea").value'), ' ¿Requisitos? 🦉 ')
    })

    await t.test('06.2 malicious Markdown, metadata, links and images never execute or auto-fetch', async () => {
      await navigate()
      const value = answer('# Título\n\n**Énfasis** y `rm -rf fake`\n\n- Uno\n- Dos\n\n' +
        '[Externo](https://example.com/docs) [JS](javascript:alert(1)) [Archivo](file:///etc/passwd) ' +
        '[Relativo](/status) [Falso fragmento](#source-999) [Datos](data:text/html,evil) ' +
        '[Entidad](javascript&colon;alert(1)) [Credencial](https://user:pass@example.com) ' +
        '[Sin esquema](//evil.example)\n\n' +
        '![Rastreador](https://evil.example/tracker.png)\n\n' +
        '<script>window.PWNED_062=true</script>\n\n<img src=x onerror="window.PWNED_062=true">\n\n' +
        'ID no permitido chk_' + 'f'.repeat(64) + ' y [999].')
      value.sources[0].heading = '<img src=x onerror=alert(1)>'
      value.sources[0].path = '<svg onload=alert(1)>.md'
      value.sources[0].text = '<script>window.PWNED_062=true</script>\r\n[mal](javascript:alert(1))'
      await submitAnswer(value)
      assert.equal(await evaluate('window.PWNED_062 === undefined'), true)
      assert.equal(await evaluate('document.querySelectorAll(".answer-panel img,.answer-panel script,.answer-panel iframe,.answer-panel svg").length'), 0)
      assert.equal(await evaluate('document.querySelectorAll(".answer-markdown a").length'), 1)
      assert.deepEqual(await evaluate('Array.from(document.querySelectorAll(".answer-markdown a"), a=>[a.href,a.target,a.rel,a.referrerPolicy])'), [
        ['https://example.com/docs', '_blank', 'noopener noreferrer', 'no-referrer'],
      ])
      assert.equal(await evaluate('document.querySelectorAll(".answer-markdown ul li").length'), 2)
      assert.equal(await evaluate('document.querySelector(".source-snippet").textContent'), value.sources[0].text)
      assert.equal(await evaluate('document.querySelectorAll(".sources summary").length'), 2)
      assert.match(await evaluate('document.querySelector(".answer-markdown").textContent'), /\[999\]/)
      assert.equal(await evaluate('document.querySelectorAll(".sources details")[0].dataset.sourceId'), value.sources[0].chunk_id)
    })

    await t.test('06.2 insufficient result has no citations; edit/start/error discard stale response', async () => {
      await navigate()
      const value = { ...answer(), status: 'insufficient_evidence', sources: [],
        answer: 'No encontré información suficiente en la documentación indexada' }
      await submitAnswer(value)
      assert.equal(await evaluate('document.querySelector("#answer-heading").textContent'), 'Información insuficiente')
      assert.equal(await evaluate('document.querySelectorAll(".sources summary").length'), 0)
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text: ' nueva' })
      await until('!document.querySelector(".answer-panel")')
      const original = await evaluate('document.querySelector("textarea").value')
      await evaluate('document.querySelector("form").requestSubmit()')
      await until('document.querySelector("textarea").disabled')
      await evaluate(`window.screenFixture.resolve(${JSON.stringify(answer())})`)
      await until('Boolean(document.querySelector(".answer-panel"))')
      await evaluate('document.querySelector("form").requestSubmit()')
      await until('document.querySelector("textarea").disabled && !document.querySelector(".answer-panel")')
      await evaluate('window.screenFixture.reject()')
      await until('document.querySelector("[role=alert]").textContent.includes("reintentarlo")')
      assert.equal(await evaluate('document.querySelector("textarea").value'), original)
      assert.equal(await evaluate('document.querySelector(".answer-panel") === null'), true)
      await evaluate('document.querySelector("form").requestSubmit()')
      await until('document.querySelector("textarea").disabled')
      await evaluate(`window.screenFixture.resolve(${JSON.stringify(answer())})`)
      await until('Boolean(document.querySelector(".answer-panel"))')
      assert.equal(await evaluate('document.querySelector("textarea").value'), original)
    })

    await t.test('06.2 malformed response is atomic, generic, recoverable and preserves question', async () => {
      await navigate()
      const value = answer('SECRET_BAD_RESPONSE')
      value.sources[1].chunk_id = value.sources[0].chunk_id
      await submitAnswer(value)
      assert.equal(await evaluate('document.querySelector(".answer-panel") === null'), true)
      assert.match(await evaluate('document.querySelector("[role=alert]").textContent'), /puedes reintentarlo/)
      assert.equal(await evaluate('document.body.innerText.includes("SECRET_BAD_RESPONSE")'), false)
      assert.equal(await evaluate('document.querySelector("textarea").value'), ' ¿Requisitos? 🦉 ')
      assert.equal(await evaluate('document.querySelector("button").disabled'), false)
    })

    await t.test('no API, storage or browser runtime errors were introduced', async () => {
      assert.deepEqual(await evaluate('window.unexpectedFetches'), [])
      assert.equal(await evaluate('localStorage.length + sessionStorage.length'), 0)
      const errors = cdp.events.filter((event) => event.method === 'Runtime.exceptionThrown')
      assert.deepEqual(errors, [])
      const requests = cdp.events.filter((event) => event.method === 'Network.requestWillBeSent')
      assert.ok(requests.length > 0)
      assert.ok(requests.every((event) => event.params.request.url.startsWith(`${origin}/`)))
    })
  } finally {
    cdp?.close()
    await stop(browser?.child)
    await stop(vite?.child)
    await rm(profile, { recursive: true, force: true })
  }
})
