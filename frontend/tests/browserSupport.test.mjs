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
