import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const source = await readFile(new URL('../src/answerState.ts', import.meta.url), 'utf8')
const { outputText, diagnostics } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2023 }, reportDiagnostics: true,
})
assert.deepEqual(diagnostics, [])
const { validateAnswer, safeLink } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`)
const citation = { chunk_id: `chk_${'a'.repeat(64)}`, document_id: `doc_${'b'.repeat(64)}`,
  path: 'sub/á.md', heading: 'Installation', start_line: 2, end_line: 4, text: 'Text\r\n🦉', score: 0.2 }
const make = () => ({ status: 'answered', answer: '**Yes**', sources: [{ ...citation }], elapsed_ms: 25,
  models_used: { llm: 'qwen3:4b', embedding: 'embeddinggemma:latest' } })

test('lossless typed projection, repeated document/path chunks remain distinct, no object aliases', () => {
  const value = make()
  value.sources.push({ ...citation, chunk_id: `chk_${'c'.repeat(64)}`, start_line: 8, end_line: 9 })
  const result = validateAnswer(value)
  assert.deepEqual(result, value)
  value.sources[0].text = 'changed after validation'
  value.models_used.llm = 'changed'
  assert.equal(result.sources[0].text, citation.text)
  assert.equal(result.models_used.llm, 'qwen3:4b')
  assert.equal(result.sources.length, 2)
})

test('insufficient evidence has no invented source, missing headings and whitespace chunks are legal', () => {
  const value = make()
  value.status = 'insufficient_evidence'; value.sources = []; value.models_used.llm = null
  assert.deepEqual(validateAnswer(value), value)
  const blank = make(); blank.sources[0].heading = ''; blank.sources[0].text = '\n  '
  assert.equal(validateAnswer(blank).sources[0].text, '\n  ')
})

for (const [name, change] of [
  ['unknown status', (v) => { v.status = 'ok' }],
  ['no answered source', (v) => { v.sources = [] }],
  ['insufficient with sources', (v) => { v.status = 'insufficient_evidence' }],
  ['duplicate chunk', (v) => { v.sources.push({ ...v.sources[0] }) }],
  ['bad chunk id', (v) => { v.sources[0].chunk_id = 'chk_fake' }],
  ['bad document id', (v) => { v.sources[0].document_id = 'unknown' }],
  ['absolute path', (v) => { v.sources[0].path = '/etc/passwd' }],
  ['traversal path', (v) => { v.sources[0].path = 'sub/../secret.md' }],
  ['float lines', (v) => { v.sources[0].start_line = 1.5 }],
  ['bool lines', (v) => { v.sources[0].end_line = true }],
  ['reversed lines', (v) => { v.sources[0].end_line = 1 }],
  ['infinite score', (v) => { v.sources[0].score = Infinity }],
  ['empty snippet', (v) => { v.sources[0].text = '' }],
  ['negative time', (v) => { v.elapsed_ms = -1 }],
  ['missing model', (v) => { delete v.models_used.embedding }],
  ['NUL', (v) => { v.answer = 'a\0b' }],
  ['surrogate', (v) => { v.sources[0].heading = '\ud800' }],
  ['too many sources', (v) => { v.sources = Array.from({ length: 21 }, () => ({ ...citation })) }],
  ['field limit', (v) => { v.answer = 'a'.repeat(100001) }],
  ['aggregate limit', (v) => { v.sources[0].text = v.sources[0].heading = v.sources[0].path = 'x'.repeat(100000); v.answer = 'x'.repeat(100000); v.models_used.llm = v.models_used.embedding = 'x'.repeat(100000) }],
]) {
  test(`malformed ${name} is rejected atomically`, () => {
    const value = make(); change(value); assert.throws(() => validateAnswer(value), /Invalid answer/)
  })
}

test('primitive payloads rejected and exact field bound accepted without truncation', () => {
  for (const value of [null, [], 'SECRET', 1, true, {}]) assert.throws(() => validateAnswer(value))
  const value = make(); value.answer = 'a'.repeat(100000)
  assert.equal(validateAnswer(value).answer, value.answer)
})

test('only explicit absolute HTTP(S) links, no credentials or normalization tricks', () => {
  for (const value of ['https://example.com/a?b=1#fragment', 'http://example.com/', 'HTTPS://example.com/🦉']) {
    assert.equal(safeLink(value), new URL(value).href)
  }
  for (const value of ['javascript:alert(1)', 'JaVaScRiPt:alert(1)', 'data:text/html,hi', 'vbscript:x',
    'file:///etc/passwd', '//evil.test', '/health', '../file.md', '#source-1', 'mailto:a@b.com',
    'https://user:pw@example.com', 'https://@example.com', 'https:///example.com', 'http:////evil.test',
    ' https://example.com', 'https://example.com/\nfoo', 'https://example.com/\0foo',
    'https://example.com/\u007ffoo', 'https://example.com/\u0085foo', 'https:\\evil.test',
    'https://example.com/a b', 'https://', 'https://%zz', '%68ttps://example.com']) assert.equal(safeLink(value), undefined, value)
})
