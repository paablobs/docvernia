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
  })) return 'The question contains invalid characters.'
  if (!question.trim()) return 'Write a question about your documentation.'
  if (characters.length > MAX_QUESTION_CHARACTERS) {
    return `The question cannot exceed ${MAX_QUESTION_CHARACTERS} characters.`
  }
  return null
}

export function submissionBlock(state: ScreenState, hasHandler: boolean): string | null {
  if (!hasHandler) return 'Interface not connected: submitting to the API is not wired up yet.'
  if (!state.availability.ready) return state.availability.reason || 'Submitting is not available.'
  if (state.ollama !== 'available' || state.index !== 'available') {
    return 'Check Ollama and the index before sending a question.'
  }
  return null
}
