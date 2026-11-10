import { validateAnswer } from './answerState'
import type { Answer } from './answerState'
import { questionProblem } from './screenState'
import type { ScreenState } from './screenState'

export const API_ORIGIN = 'http://127.0.0.1:8000'
export const STATUS_LIMIT_BYTES = 65536
export const ANSWER_LIMIT_BYTES = 4 * 1024 * 1024

export const CHECKING: ScreenState = {
  ollama: 'checking', index: 'checking',
  availability: { ready: false, reason: 'Comprobando metadatos de la API local…' },
}
export const STATUS_FAILED: ScreenState = {
  ollama: 'error', index: 'error',
  availability: { ready: false, reason: 'No se pudo consultar la API local. Comprueba http://127.0.0.1:8000 y actualiza el estado.' },
}

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid API status')
  return value as Record<string, unknown>
}
function oneOf<T extends string>(value: unknown, allowed: readonly T[]): T {
  if (!allowed.includes(value as T)) throw new Error('Invalid API status')
  return value as T
}
function text(value: unknown): boolean {
  return typeof value === 'string' && value.length > 0 && value.length <= 1000 &&
    Array.from(value).every((character) => {
      const code = character.charCodeAt(0)
      return code !== 0 && !(character.length === 1 && code >= 0xd800 && code <= 0xdfff)
    })
}
function nullableText(value: unknown) {
  if (value !== null && !text(value)) throw new Error('Invalid API status')
}

// Projection only: never expose arbitrary server strings or turn metadata into vector readiness.
export function projectStatus(value: unknown): ScreenState {
  const root = object(value), ollama = object(root.ollama), models = object(root.models)
  const index = object(root.index)
  const service = oneOf(ollama.state, ['reachable', 'unavailable', 'unknown'])
  nullableText(ollama.version); nullableText(ollama.code)
  const selected = [models.llm, models.embedding].map((value) => {
    const model = object(value)
    if (!text(model.name)) throw new Error('Invalid API status')
    const downloaded = oneOf(model.downloaded, ['present', 'missing', 'unknown'])
    const locality = oneOf(model.locality, ['local', 'remote', 'unknown'])
    oneOf(model.residency, ['unknown'])
    nullableText(model.code)
    return { downloaded, locality }
  })
  const indexState = oneOf(index.state, ['catalog_validated', 'missing', 'busy', 'unavailable'])
  oneOf(index.semantic_compatibility, ['not_checked']); nullableText(index.code)
  if (index.documents !== null && (!Number.isSafeInteger(index.documents) || (index.documents as number) < 0)) {
    throw new Error('Invalid API status')
  }
  if (indexState === 'catalog_validated' && index.documents === null) throw new Error('Invalid API status')
  const ollamaView: ScreenState['ollama'] = service === 'unavailable' ? 'unavailable' :
    service !== 'reachable' ? 'error' : selected.some((model) => model.downloaded === 'missing') ? 'missing-model' :
      selected.every((model) => model.downloaded === 'present' && model.locality === 'local') ? 'available' : 'error'
  const indexView: ScreenState['index'] = indexState === 'catalog_validated' ?
    (index.documents === 0 ? 'empty' : 'available') : indexState === 'unavailable' ? 'error' : indexState
  return {
    ollama: ollamaView, index: indexView,
    availability: ollamaView === 'available' && indexView === 'available' ? { ready: true } :
      { ready: false, reason: 'No se habilita el envío con estos metadatos. Revisa Ollama y el índice; después actualiza el estado.' },
  }
}

async function readJSON(response: Response, limit: number): Promise<unknown> {
  if (response.headers.get('content-type')?.split(';')[0].trim().toLowerCase() !== 'application/json') {
    void response.body?.cancel().catch(() => {})
    throw new Error('Invalid API response')
  }
  const reader = response.body?.getReader()
  if (!reader) throw new Error('Invalid API response')
  const decoder = new TextDecoder('utf-8', { fatal: true })
  let bytes = 0, json = '', complete = false
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) { complete = true; break }
      bytes += value.byteLength
      if (bytes > limit) throw new Error('API response exceeds UI limit')
      json += decoder.decode(value, { stream: true })
    }
    json += decoder.decode()
    return JSON.parse(json) as unknown
  } finally {
    if (!complete) void reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}

async function request(path: '/status' | '/ask', limit: number, init: RequestInit): Promise<unknown> {
  const url = API_ORIGIN + path
  const response = await fetch(url, {
    ...init, credentials: 'omit', redirect: 'error', cache: 'no-store', referrerPolicy: 'no-referrer',
  })
  if (response.status !== 200 || response.redirected || (response.url && response.url !== url)) {
    // Error payloads are deliberately not read, logged, retained or shown.
    void response.body?.cancel().catch(() => {})
    throw new Error('Local API request failed')
  }
  return readJSON(response, limit)
}

export async function loadStatus(signal: AbortSignal): Promise<ScreenState> {
  return projectStatus(await request('/status', STATUS_LIMIT_BYTES, {
    method: 'GET', headers: { Accept: 'application/json' }, signal,
  }))
}

export async function ask(question: string): Promise<Answer> {
  if (questionProblem(question)) throw new Error('Invalid question')
  return validateAnswer(await request('/ask', ANSWER_LIMIT_BYTES, {
    method: 'POST', headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify({ query: question }),
  }))
}
