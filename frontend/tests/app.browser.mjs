// Actual App/client/rendering with fetch replaced at the browser boundary, no Ollama.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { chromium, launch, stop } from './browserSupport.mjs'

const status = { ollama: { state: 'reachable', version: '0.40.13', code: null },
  models: { llm: { name: 'qwen3:4b', downloaded: 'present', locality: 'local', residency: 'unknown', code: null },
    embedding: { name: 'embeddinggemma:latest', downloaded: 'present', locality: 'local', residency: 'unknown', code: null } },
  index: { state: 'catalog_validated', documents: 10, semantic_compatibility: 'not_checked', code: null } }
const result = { status: 'answered', answer: '**Respuesta de prueba** con `código`.', elapsed_ms: 50,
  models_used: { llm: 'qwen3:4b', embedding: 'embeddinggemma:latest' }, sources: [{
    chunk_id: `chk_${'a'.repeat(64)}`, document_id: `doc_${'b'.repeat(64)}`, path: 'guía.md', heading: 'Sección',
    start_line: 2, end_line: 4, text: 'Texto original\r\n🦉', score: 0.7,
  }] }

const injection = `(() => {
  const good = ${JSON.stringify(status)}, answer = ${JSON.stringify(result)};
  const clone = value => JSON.parse(JSON.stringify(value));
  window.apiMock = { calls: [], status: good, answer, statusCode: 200, askCode: 200,
    holdStatus: location.search.includes('held'), holdAsk: false, pendingStatus: [], pendingAsk: [], statusSignals: [], offline: false };
  window.fetch = async (url, init) => {
    const f = window.apiMock;
    if (!['http://127.0.0.1:8000/status','http://127.0.0.1:8000/ask'].includes(String(url))) throw new Error('Unexpected fetch');
    f.calls.push({ url: String(url), method: init.method, body: init.body, credentials: init.credentials,
      redirect: init.redirect, cache: init.cache, referrerPolicy: init.referrerPolicy });
    const isStatus = String(url).endsWith('/status');
    if (isStatus) f.statusSignals.push(init.signal);
    if (f.offline) throw new Error('SECRET_NETWORK');
    if ((isStatus && f.holdStatus) || (!isStatus && f.holdAsk)) {
      return new Promise(resolve => f[isStatus ? 'pendingStatus' : 'pendingAsk'].push((value, code=200) =>
        resolve(new Response(JSON.stringify(value), {status:code,headers:{'Content-Type':'application/json'}}))));
    }
    return new Response(JSON.stringify(clone(isStatus ? f.status : f.answer)),
      { status: isStatus ? f.statusCode : f.askCode, headers: {'Content-Type':'application/json'} });
  };
})();`

test('06.3 connected App recovery, network boundary and responsive review (synthetic API)', { timeout: 90000 }, async (t) => {
  let vite, browser
  try {
    vite = launch(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '0'], /http:\/\/127\.0\.0\.1:\d+\//)
    const origin = (await vite.ready).replace(/\/$/, '')
    browser = await chromium()
    const { send, evaluate, until, key } = browser
    await send('Page.addScriptToEvaluateOnNewDocument', { source: injection })
    let navigation = 0
    async function navigate() {
      const url = `${origin}/?test=${++navigation}`
      await send('Page.navigate', { url })
      await until(`location.href === ${JSON.stringify(url)} && Boolean(window.apiMock) && document.querySelector('.status-card')?.dataset.state === 'available'`)
    }
    async function input(text) {
      await evaluate('document.querySelector("textarea").focus()')
      await send('Input.insertText', { text })
      await until('!document.querySelector("form button").disabled')
    }
    const clickRefresh = () => evaluate('document.querySelector(".refresh-status").click()')
    const submit = () => evaluate('document.querySelector("form").requestSubmit()')

    await t.test('mount reads only status, fixed loopback and privacy policy; no polling or unsolicited POST', async () => {
      await navigate()
      const calls = await evaluate('window.apiMock.calls')
      assert.ok(calls.length > 0)
      assert.ok(calls.every((c) => c.url === 'http://127.0.0.1:8000/status' && c.method === 'GET'))
      for (const call of calls) {
        assert.equal(call.credentials, 'omit'); assert.equal(call.redirect, 'error')
        assert.equal(call.cache, 'no-store'); assert.equal(call.referrerPolicy, 'no-referrer')
      }
      assert.match(await evaluate('document.body.innerText'), /compatibilidad vectorial/)
      assert.equal(await evaluate('document.querySelector("form button").disabled'), true)
      await input(' ¿Python? 🦉\n ')
      await submit()
      await until('Boolean(document.querySelector(".answer-panel"))')
      const posts = (await evaluate('window.apiMock.calls')).filter((c) => c.method === 'POST')
      assert.equal(posts.length, 1); assert.deepEqual(JSON.parse(posts[0].body), { query: ' ¿Python? 🦉\n ' })
      assert.equal(await evaluate('document.querySelector(".source-snippet").textContent'), result.sources[0].text)
    })

    await t.test('busy/missing/empty/remote/invalid status block safely; manual refresh restores without losing question', async () => {
      await navigate(); await input('Pregunta preservada')
      for (const [modify, expected] of [
        ['f.status.index.state="busy"; f.status.index.documents=null', 'Índice ocupado'],
        ['f.status.index.state="missing"; f.status.index.documents=null', 'Índice ausente'],
        ['f.status.index.documents=0', 'Índice vacío'],
        ['f.status.models.llm.downloaded="missing"', 'Falta un modelo'],
        ['f.status.models.llm.locality="remote"', 'Error de estado'],
        ['f.status.index.documents="SECRET_INVALID"', 'No se pudo consultar la API local'],
      ]) {
        await evaluate(`{ const f=window.apiMock; f.status=${JSON.stringify(status)}; ${modify}; }`)
        await clickRefresh()
        await until(`document.querySelector('.refresh-status').getAttribute('aria-disabled') === 'false' && document.body.innerText.includes(${JSON.stringify(expected)})`)
        assert.equal(await evaluate('document.querySelector("form button").disabled'), true)
        assert.equal(await evaluate('document.querySelector("textarea").value'), 'Pregunta preservada')
        assert.equal(await evaluate('document.body.innerText.includes("SECRET")'), false)
      }
      await evaluate(`window.apiMock.status=${JSON.stringify(status)}`); await clickRefresh()
      await until('!document.querySelector("form button").disabled')
      await submit(); await until('Boolean(document.querySelector(".answer-panel"))')
    })

    await t.test('transport, HTTP409/422/503 and malformed answers are recoverable, no retries or secret payloads', async () => {
      await navigate(); await input('Error recuperable')
      for (const code of [409, 422, 503, 200]) {
        await evaluate(`window.apiMock.askCode=${code}; window.apiMock.answer={message:'SECRET_PROVIDER',details:{query:'SECRET_QUERY'}}`)
        const before = await evaluate('window.apiMock.calls.length')
        await evaluate('document.querySelector("textarea").focus()')
        await submit()
        await until('document.querySelector(".request-error").textContent.includes("reintentarlo") && !document.querySelector("textarea").disabled')
        assert.equal(await evaluate('window.apiMock.calls.length'), before + 1)
        assert.equal(await evaluate('document.querySelector("textarea").value'), 'Error recuperable')
        assert.equal(await evaluate('document.body.innerText.includes("SECRET")'), false)
        assert.equal(await evaluate('document.querySelector(".answer-panel") === null'), true)
        assert.equal(await evaluate('[document.querySelector("textarea"), document.querySelector("form button")].includes(document.activeElement)'), true, await evaluate('document.activeElement.outerHTML'))
        assert.equal(await evaluate('getComputedStyle(document.activeElement).outlineStyle'), 'solid')
      }
      await evaluate('window.apiMock.offline=true'); await submit()
      await until('!document.querySelector("textarea").disabled')
      await evaluate(`window.apiMock.offline=false; window.apiMock.askCode=200; window.apiMock.answer=${JSON.stringify(result)}`)
      await submit(); await until('Boolean(document.querySelector(".answer-panel"))')
      assert.equal(await evaluate('document.querySelector("textarea").value'), 'Error recuperable')
    })

    await t.test('deferred HTTP failure restores lost submit focus after real pending disable', async () => {
      await navigate(); await input('Fallo diferido')
      await evaluate('window.apiMock.holdAsk=true; document.querySelector("form button").focus()')
      await key('Enter', 'Enter', 13)
      await until('document.querySelector("textarea").disabled && document.querySelector("form button").disabled')
      assert.equal(await evaluate('document.activeElement === document.body'), true)
      await evaluate('window.apiMock.pendingAsk.shift()({message:"SECRET"},409)')
      await until('document.querySelector(".request-error").textContent.includes("reintentarlo") && document.activeElement === document.querySelector("form button")')
      assert.equal(await evaluate('document.querySelector("textarea").value'), 'Fallo diferido')
      assert.equal(await evaluate('document.body.innerText.includes("SECRET")'), false)
      assert.equal(await evaluate('window.apiMock.calls.filter(c=>c.method==="POST").length'), 1)
    })

    await t.test('both completion orders keep refresh focus, one GET/POST and preserved pending query', async () => {
      for (const order of ['GET-first', 'POST-first']) {
        await navigate(); await input('Solicitud pendiente')
        const initialGets = await evaluate('window.apiMock.calls.filter(c=>c.method==="GET").length')
        await evaluate('window.apiMock.holdAsk=true; document.querySelector("form button").focus()')
        await key('Enter', 'Enter', 13)
        await until('document.querySelector("textarea").disabled')
        await evaluate('for(let i=0;i<2;i++) document.querySelector("form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}))')
        assert.equal(await evaluate('window.apiMock.pendingAsk.length'), 1)
        await evaluate('window.apiMock.holdStatus=true; document.querySelector(".refresh-status").focus()')
        await key('Enter', 'Enter', 13)
        await until('window.apiMock.pendingStatus.length===1')
        await key('Enter', 'Enter', 13); await key(' ', 'Space', 32); await key('Enter', 'Enter', 13)
        assert.equal(await evaluate('window.apiMock.pendingStatus.length'), 1)
        assert.equal(await evaluate('document.activeElement.className'), 'refresh-status')
        assert.equal(await evaluate('document.querySelector(".refresh-status").getAttribute("aria-disabled")'), 'true')
        assert.equal(await evaluate('document.querySelector("textarea").value'), 'Solicitud pendiente')
        assert.equal(await evaluate('document.querySelector("textarea").disabled'), true)
        if (order === 'GET-first') {
          await evaluate(`window.apiMock.pendingStatus.shift()(${JSON.stringify(status)})`)
          await until('document.querySelector(".refresh-status").getAttribute("aria-disabled") === "false"')
          assert.equal(await evaluate('document.querySelector("textarea").disabled'), true)
        }
        await evaluate(`window.apiMock.pendingAsk.shift()(${JSON.stringify(result)})`)
        await until('Boolean(document.querySelector(".answer-panel")) && !document.querySelector("textarea").disabled')
        if (order === 'POST-first') await evaluate(`window.apiMock.pendingStatus.shift()(${JSON.stringify(status)})`)
        await until('document.querySelector(".refresh-status").getAttribute("aria-disabled") === "false"')
        await evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
        assert.equal(await evaluate('document.activeElement.className'), 'refresh-status', order)
        assert.equal(await evaluate('document.querySelector("textarea").value'), 'Solicitud pendiente')
        assert.equal(await evaluate('window.apiMock.calls.filter(c=>c.method==="POST").length'), 1)
        assert.equal(await evaluate('window.apiMock.calls.filter(c=>c.method==="GET").length'), initialGets+1)
      }
    })

    await t.test('StrictMode cleanup aborts GET and ignored-abort late response cannot overwrite the active status', async () => {
      await send('Page.navigate', { url: `${origin}/?held=1` })
      await until('window.apiMock?.pendingStatus.length === 2')
      assert.equal(await evaluate('window.apiMock.statusSignals[0].aborted'), true)
      assert.equal(await evaluate('window.apiMock.statusSignals[1].aborted'), false)
      await evaluate(`window.apiMock.pendingStatus[1](${JSON.stringify(status)})`)
      await until('document.querySelector(".status-card").dataset.state === "available"')
      const stale = structuredClone(status); stale.models.llm.downloaded = 'missing'
      await evaluate(`(async () => { window.apiMock.pendingStatus[0](${JSON.stringify(stale)}); await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))); })()`)
      assert.equal(await evaluate('document.querySelector(".status-card").dataset.state'), 'available')
      assert.equal(await evaluate('document.querySelector(".refresh-status").getAttribute("aria-disabled")'), 'false')
    })

    await t.test('API unavailable during refresh preserves answer and input; subsequent refresh recovers', async () => {
      await navigate(); await input('Mantener respuesta'); await submit()
      await until('Boolean(document.querySelector(".answer-panel"))')
      await evaluate('window.apiMock.offline=true'); await clickRefresh()
      await until('document.body.innerText.includes("No se pudo consultar la API local")')
      assert.equal(await evaluate('document.querySelector("textarea").value'), 'Mantener respuesta')
      assert.equal(await evaluate('Boolean(document.querySelector(".answer-panel"))'), true)
      await evaluate('window.apiMock.offline=false'); await clickRefresh()
      await until('!document.querySelector("form button").disabled')
    })

    await t.test('desktop/mobile 320/390/768/1440 long-text reflow, keyboard source and numerical contrast', async () => {
      await navigate()
      const long = structuredClone(result)
      long.answer = '# Encabezado largo\n\n' + 'TextoSinEspacios'.repeat(2000) + '\n\n```text\n' + 'código'.repeat(5000) + '\n```'
      long.sources[0].path = 'guía/' + 'ruta'.repeat(500) + '.md'
      long.sources[0].heading = 'Sección'.repeat(500)
      long.sources[0].text = 'línea'.repeat(10000) + '\n🦉'
      await evaluate(`window.apiMock.answer=${JSON.stringify(long)}`)
      await input('Textos largos'); await submit(); await until('Boolean(document.querySelector(".answer-panel"))')
      await evaluate('document.querySelector("summary").focus()'); await key('Enter', 'Enter', 13)
      assert.equal(await evaluate('document.querySelector("details").open'), true)
      assert.equal(await evaluate('document.querySelector(".source-snippet").textContent'), long.sources[0].text)
      for (const width of [320, 390, 768, 1440]) {
        await send('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: 1, mobile: width < 600 })
        assert.equal(await evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), true, `overflow at ${width}`)
        await evaluate('document.querySelector("summary").focus()')
        assert.equal(await evaluate('getComputedStyle(document.activeElement).outlineStyle'), 'solid')
      }
      await send('Emulation.setDeviceMetricsOverride', { width: 320, height: 900, deviceScaleFactor: 1, mobile: true })
      await evaluate('document.documentElement.style.fontSize="200%"')
      assert.equal(await evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), true, '200% text at 320')
      const ratios = await evaluate(`(() => {
        const luminance = color => { const rgb = color.match(/[0-9.]+/g).slice(0,3).map(Number).map(v => {v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722; };
        const contrast = (a,b) => {a=luminance(a);b=luminance(b);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
        const pairs = [['body',':root'],['.connection-note',':root'],['.status-label','.status-card'],['.field-help','.question-panel'],['textarea','textarea'],['form button','form button'],['summary','.answer-panel'],['.answer-meta','.answer-panel']];
        const values = pairs.map(([text,bg])=>{const a=getComputedStyle(document.querySelector(text));const b=getComputedStyle(document.querySelector(bg));return [text,contrast(a.color,b.backgroundColor)]});
        const focus=getComputedStyle(document.querySelector('summary')); const bg=getComputedStyle(document.querySelector('.answer-panel'));
        values.push(['focus',contrast(focus.outlineColor,bg.backgroundColor)]);return values;
      })()`)
      for (const [name, ratio] of ratios) assert.ok(ratio >= (name === 'focus' ? 3 : 4.5), `${name}: ${ratio}`)
      t.diagnostic(`Measured text/focus contrast ratios: ${JSON.stringify(ratios)}`)
      await evaluate('document.documentElement.style.fontSize=""')
    })

    await t.test('no storage, runtime errors or non-Vite actual requests with synthetic API', async () => {
      assert.equal(await evaluate('localStorage.length + sessionStorage.length'), 0)
      assert.deepEqual(browser.events.filter((e) => e.method === 'Runtime.exceptionThrown'), [])
      assert.ok(browser.events.filter((e) => e.method === 'Network.requestWillBeSent').every((e) => e.params.request.url.startsWith(origin)))
    })
  } finally { await browser?.close(); await stop(vite?.child) }
})
