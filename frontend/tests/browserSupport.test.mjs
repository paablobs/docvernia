import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { test } from 'node:test'
import { stop } from './browserSupport.mjs'

test('browser cleanup completes when the child exits by signal', { timeout: 3000 }, async () => {
  const child = spawn(process.execPath, ['-e', 'setInterval(() => {}, 10000)'], {
    detached: true, stdio: 'ignore',
  })
  await once(child, 'spawn')
  await stop(child)
  assert.equal(child.signalCode, 'SIGTERM')
  await stop(child)
})

test('browser cleanup kills a descendant that outlives the group leader', { timeout: 8000 }, async () => {
  const stubborn = 'process.on("SIGTERM", () => {}); console.log(process.pid); setInterval(() => {}, 10000)'
  const leader = `require("node:child_process").spawn(process.execPath, ["-e", ${JSON.stringify(stubborn)}],
    { stdio: ["ignore", "inherit", "ignore"] }); setInterval(() => {}, 10000)`
  const child = spawn(process.execPath, ['-e', leader], { detached: true, stdio: ['ignore', 'pipe', 'ignore'] })
  const [data] = await once(child.stdout, 'data')
  const descendant = Number(data.toString())
  try {
    process.kill(descendant, 0) // Alive before cleanup.
    await stop(child)
    assert.equal(child.signalCode, 'SIGTERM')
    assert.throws(() => process.kill(descendant, 0), { code: 'ESRCH' })
  } finally {
    try { process.kill(descendant, 'SIGKILL') } catch { /* Already stopped. */ }
  }
})
