// Existing Chromium only; per-run processes/profile. Shared by UI smoke harnesses.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
export const delay = (ms) => new Promise((yes) => setTimeout(yes, ms))
export function launch(command, args, pattern, cwd = root) {
  const child = spawn(command, args, { cwd, detached: true, stdio: ['ignore', 'pipe', 'pipe'] })
  let output = ''
  const ready = new Promise((yes, no) => {
    const timer = setTimeout(() => no(new Error(`Startup timed out: ${output}`)), 15000)
    function consume(data) {
      output += data.toString()
      const match = output.match(pattern)
      if (match) { clearTimeout(timer); yes(match[0]) }
    }
    child.stdout.on('data', consume); child.stderr.on('data', consume)
    child.on('error', (e) => { clearTimeout(timer); no(e) })
    child.on('exit', () => { clearTimeout(timer); no(new Error(`Process exited: ${output}`)) })
  })
  return { child, ready }
}
// The whole process group must end: a helper can outlive its leader.
export async function stop(child) {
  if (!child?.pid) return
  const signal = (name) => {
    try { process.kill(-child.pid, name); return true } catch { return false } // Group is gone.
  }
  const ended = async () => {
    for (let i = 0; i < 50 && signal(0); i++) await delay(20)
    return !signal(0)
  }
  if (signal('SIGTERM') && !await ended()) {
    signal('SIGKILL')
    await ended()
  }
  if (child.exitCode === null && child.signalCode === null) {
    await new Promise((yes) => child.once('exit', yes))
  }
}
async function connect(url) {
  const ws = new WebSocket(url)
  await new Promise((yes, no) => { ws.addEventListener('open', yes, { once: true }); ws.addEventListener('error', no, { once: true }) })
  let next = 0
  const pending = new Map(), events = []
  ws.addEventListener('message', ({ data }) => {
    const message = JSON.parse(data)
    if (!message.id) { events.push(message); return }
    const call = pending.get(message.id)
    if (!call) return
    pending.delete(message.id); clearTimeout(call.timer)
    if (message.error) call.no(new Error(JSON.stringify(message.error)))
    else call.yes(message.result)
  })
  function send(method, params = {}, sessionId) {
    return new Promise((yes, no) => {
      const id = ++next
      const timer = setTimeout(() => { pending.delete(id); no(new Error(`CDP timed out: ${method}`)) }, 8000)
      pending.set(id, { yes, no, timer }); ws.send(JSON.stringify({ id, method, params, sessionId }))
    })
  }
  return { send, events, close: () => ws.close() }
}
export async function chromium() {
  const executable = process.env.CHROMIUM_BIN || ['/usr/bin/chromium', '/usr/bin/google-chrome'].find(existsSync)
  assert.ok(executable && existsSync(executable), 'Set CHROMIUM_BIN to an existing Chromium executable; no downloads.')
  const profile = await mkdtemp(join(tmpdir(), 'docvernia-app-'))
  let running, cdp
  try {
    running = launch(executable, ['--headless', '--no-sandbox', '--disable-dev-shm-usage', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--no-first-run', '--no-default-browser-check', '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], /ws:\/\/127\.0\.0\.1:\d+\/devtools\/browser\/[\w-]+/)
    cdp = await connect(await running.ready)
    const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' })
    const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true })
    const send = (method, params) => cdp.send(method, params, sessionId)
    await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable'); await send('Page.bringToFront')
    async function evaluate(expression) {
      const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
      assert.ok(!result.exceptionDetails, JSON.stringify(result.exceptionDetails))
      return result.result.value
    }
    async function until(expression, timeout = 10000) {
      const end = Date.now() + timeout
      while (Date.now() < end) { if (await evaluate(expression)) return; await delay(25) }
      throw new Error(`DOM condition timed out: ${expression}`)
    }
    async function key(key, code, virtual, modifiers = 0) {
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode: virtual, modifiers,
        ...(key === 'Enter' ? { text: '\r', unmodifiedText: '\r' } : key === ' ' ? { text: ' ', unmodifiedText: ' ' } : {}),
      })
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: virtual, modifiers })
    }
    return { send, evaluate, until, key, events: cdp.events, async close() {
      cdp.close(); await stop(running.child); await rm(profile, { recursive: true, force: true })
    } }
  } catch (e) { cdp?.close(); await stop(running?.child); await rm(profile, { recursive: true, force: true }); throw e }
}
