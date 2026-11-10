export const MAX_QUESTION_CHARACTERS = 2000

export type OllamaState =
  | 'unknown'
  | 'checking'
  | 'available'
  | 'unavailable'
  | 'missing-model'
  | 'error'

export type IndexState = 'unknown' | 'checking' | 'available' | 'missing' | 'empty' | 'busy' | 'error'

export type ScreenState = {
  ollama: OllamaState
  index: IndexState
  availability: { ready: true } | { ready: false; reason: string }
}

export function questionProblem(question: string): string | null {
  const characters = Array.from(question)
  if (characters.some((character) => {
    const code = character.charCodeAt(0)
    return character === '\0' || (character.length === 1 && code >= 0xd800 && code <= 0xdfff)
  })) return 'La pregunta contiene caracteres no válidos.'
  if (!question.trim()) return 'Escribe una pregunta sobre tu documentación.'
  if (characters.length > MAX_QUESTION_CHARACTERS) {
    return `La pregunta no puede superar los ${MAX_QUESTION_CHARACTERS} caracteres.`
  }
  return null
}

export function submissionBlock(state: ScreenState, hasHandler: boolean): string | null {
  if (!hasHandler) return 'Interfaz sin conexión: el envío a la API todavía no está conectado.'
  if (!state.availability.ready) return state.availability.reason || 'El envío no está disponible.'
  if (state.ollama !== 'available' || state.index !== 'available') {
    return 'Comprueba Ollama y el índice antes de enviar una pregunta.'
  }
  return null
}
