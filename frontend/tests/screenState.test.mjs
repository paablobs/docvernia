import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

// Use the pinned compiler, not Node's version-dependent native TypeScript stripping.
const source = await readFile(new URL('../src/screenState.ts', import.meta.url), 'utf8')
const { outputText, diagnostics } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2023 },
  reportDiagnostics: true,
})
assert.deepEqual(diagnostics, [])
const { MAX_QUESTION_CHARACTERS, questionProblem, submissionBlock } =
  await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`)

const ready = { ollama: 'available', index: 'available', availability: { ready: true } }

test('empty and whitespace questions cannot be submitted', () => {
  for (const value of ['', ' ', '\n\t', '\u2003']) assert.ok(questionProblem(value))
})

test('question code-point limit matches Python rather than UTF-16 length', () => {
  assert.equal(MAX_QUESTION_CHARACTERS, 2000)
  for (const character of ['a', 'ñ', '🦉']) {
    assert.equal(questionProblem(character.repeat(2000)), null)
    assert.ok(questionProblem(character.repeat(2001)))
  }
})

test('reject NUL and malformed Unicode, accept valid pairs and original whitespace', () => {
  for (const value of ['a\0b', '\ud800', '\udfff', 'x\ud800y']) assert.ok(questionProblem(value))
  for (const value of ['\ud83e\udd89', ' ¿Cómo?\n\n', 'e\u0301']) assert.equal(questionProblem(value), null)
})

test('callback alone cannot imply operational availability', () => {
  assert.ok(submissionBlock({ ...ready, availability: { ready: false, reason: 'Sin comprobar' } }, true))
  assert.ok(submissionBlock({ ...ready, availability: { ready: false, reason: '' } }, true))
  assert.ok(submissionBlock(ready, false))
  assert.equal(submissionBlock(ready, true), null)
})

test('all unknown, absent, empty, checking and error states fail closed', () => {
  for (const ollama of ['unknown', 'checking', 'unavailable', 'missing-model', 'error']) {
    assert.ok(submissionBlock({ ...ready, ollama }, true), ollama)
  }
  for (const index of ['unknown', 'checking', 'missing', 'empty', 'busy', 'error']) {
    assert.ok(submissionBlock({ ...ready, index }, true), index)
  }
})
