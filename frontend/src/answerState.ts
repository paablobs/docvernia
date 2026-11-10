// Presentation boundary only: does not authenticate provenance or connect to the API.
export type Source = Readonly<{
  chunk_id: string; document_id: string; path: string; heading: string
  start_line: number; end_line: number; text: string; score: number
}>
export type Answer = Readonly<{
  status: 'answered' | 'insufficient_evidence'
  answer: string; sources: readonly Source[]; elapsed_ms: number
  models_used: Readonly<{ llm: string | null; embedding: string }>
}>

const MAX_FIELD = 100000
const MAX_TOTAL = 500000

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid answer')
  return value as Record<string, unknown>
}

function text(value: unknown, allowEmpty = false): string {
  if (typeof value !== 'string' || value.length > MAX_FIELD || value.includes('\0') ||
    (!allowEmpty && !value.trim())) throw new Error('Invalid answer')
  for (const char of value) {
    const point = char.codePointAt(0)!
    if (point >= 0xd800 && point <= 0xdfff) throw new Error('Invalid answer')
  }
  return value
}

function integer(value: unknown, minimum: number): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < minimum) {
    throw new Error('Invalid answer')
  }
  return value
}

export function validateAnswer(value: unknown): Answer {
  const raw = object(value)
  if (raw.status !== 'answered' && raw.status !== 'insufficient_evidence') throw new Error('Invalid answer')
  const answer = text(raw.answer)
  if (!Array.isArray(raw.sources) || raw.sources.length > 20) throw new Error('Invalid answer')
  const ids = new Set<string>()
  const sources = raw.sources.map((item): Source => {
    const source = object(item)
    const chunk_id = text(source.chunk_id)
    const document_id = text(source.document_id)
    if (!/^chk_[0-9a-f]{64}$/.test(chunk_id) || !/^doc_[0-9a-f]{64}$/.test(document_id) || ids.has(chunk_id)) {
      throw new Error('Invalid answer')
    }
    ids.add(chunk_id)
    const path = text(source.path)
    if (path.startsWith('/') || path.split('/').some((part) => !part || part === '.' || part === '..')) {
      throw new Error('Invalid answer')
    }
    const start_line = integer(source.start_line, 1)
    const end_line = integer(source.end_line, start_line)
    if (typeof source.score !== 'number' || !Number.isFinite(source.score)) throw new Error('Invalid answer')
    const snippet = text(source.text, true)
    if (!snippet.length) throw new Error('Invalid answer')
    return { chunk_id, document_id, path, heading: text(source.heading, true), start_line, end_line,
      text: snippet, score: source.score }
  })
  // Match the existing backend contract; never manufacture or salvage citations.
  if ((raw.status === 'answered' && sources.length === 0) ||
    (raw.status === 'insufficient_evidence' && sources.length !== 0)) throw new Error('Invalid answer')
  const models = object(raw.models_used)
  const models_used = { llm: models.llm === null ? null : text(models.llm), embedding: text(models.embedding) }
  const elapsed_ms = integer(raw.elapsed_ms, 0)
  const total = answer.length + models_used.embedding.length + (models_used.llm?.length ?? 0) +
    sources.reduce((sum, s) => sum + s.path.length + s.heading.length + s.text.length +
      s.chunk_id.length + s.document_id.length, 0)
  if (total > MAX_TOTAL) throw new Error('Invalid answer')
  return { status: raw.status, answer, sources, models_used, elapsed_ms }
}

export function safeLink(value: string): string | undefined {
  // Check ORIGINAL syntax before WHATWG normalization; no relative, scheme-relative or file URLs.
  if (!/^https?:\/\/[^/?#]+(?:[/?#]|$)/i.test(value) ||
    /^[a-z]+:\/\/[^/?#]*@/i.test(value) ||
    /[\s\\]/u.test(value) ||
    Array.from(value).some((char) => char.charCodeAt(0) < 32 ||
      (char.charCodeAt(0) >= 127 && char.charCodeAt(0) <= 159))) return undefined
  try {
    const url = new URL(value)
    if (!url.hostname || url.username || url.password || !['http:', 'https:'].includes(url.protocol)) return undefined
    return url.href
  } catch { return undefined }
}
