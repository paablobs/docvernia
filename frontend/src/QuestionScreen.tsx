import { useEffect, useRef, useState } from 'react'
import AnswerView from './AnswerView'
import { validateAnswer } from './answerState'
import type { Answer } from './answerState'
import type { FormEvent } from 'react'
import { MAX_QUESTION_CHARACTERS, questionProblem, submissionBlock } from './screenState'
import type { IndexState, OllamaState, ScreenState } from './screenState'

const OLLAMA_COPY: Record<OllamaState, [string, string]> = {
  unknown: ['Sin comprobar', 'Todavía no se ha consultado Ollama.'],
  checking: ['Comprobando', 'Consultando el estado de Ollama…'],
  available: ['Modelos presentes', 'Su presencia no comprueba que la inferencia funcione.'],
  unavailable: ['No disponible', 'No se puede contactar con Ollama. Comprueba el servicio local.'],
  'missing-model': ['Falta un modelo', 'Revisa los modelos configurados desde la terminal.'],
  error: ['Error de estado', 'No se pudo comprobar Ollama. No se presupone su disponibilidad.'],
}

const INDEX_COPY: Record<IndexState, [string, string]> = {
  unknown: ['Sin comprobar', 'Todavía no se ha consultado el índice.'],
  checking: ['Comprobando', 'Consultando el estado del índice…'],
  available: ['Catálogo disponible', 'La compatibilidad vectorial aún debe comprobarse al consultar.'],
  missing: ['Índice ausente', 'Indexa los Markdown desde la terminal, con la API detenida.'],
  empty: ['Índice vacío', 'No hay documentos indexados. Revisa el corpus desde la terminal.'],
  busy: ['Índice ocupado', 'Espera y actualiza el estado antes de consultar.'],
  error: ['Error de índice', 'No se pudo validar el índice. Revisa su estado antes de consultar.'],
}

type Props = {
  state: ScreenState
  onSubmit?: (question: string) => Promise<Answer | void>
  onRefresh?: () => void
  refreshing?: boolean
  connectionNote?: string
}

type RequestState = 'idle' | 'submitting' | 'error'

export default function QuestionScreen({ state, onSubmit, onRefresh, refreshing = false, connectionNote }: Props) {
  const [question, setQuestion] = useState('')
  const [request, setRequest] = useState<RequestState>('idle')
  const [result, setResult] = useState<Answer | null>(null)
  const busy = useRef(false)
  const restoreFocus = useRef(false)
  const button = useRef<HTMLButtonElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const problem = questionProblem(question)
  const blocked = submissionBlock(state, Boolean(onSubmit))
  const pending = request === 'submitting'
  const ollama = OLLAMA_COPY[state.ollama]
  const index = INDEX_COPY[state.index]

  useEffect(() => {
    // Restore focus lost by disabling a control, but do not steal it after navigation.
    if (!pending && restoreFocus.current) {
      restoreFocus.current = false
      if (document.hasFocus() && document.activeElement === document.body) {
        if (!button.current?.disabled) button.current?.focus()
        else input.current?.focus()
      }
    }
  }, [pending])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy.current || problem || blocked || !onSubmit) return
    busy.current = true
    restoreFocus.current = document.activeElement === button.current ||
      document.activeElement === input.current
    setResult(null)
    setRequest('submitting')
    try {
      const response = await onSubmit(question)
      if (response !== undefined) setResult(validateAnswer(response))
      setRequest('idle')
    } catch {
      // Never render arbitrary provider errors, paths or HTML from a failed request.
      setRequest('error')
    } finally {
      busy.current = false
    }
  }

  return (
    <>
      <a className="skip-link" href="#question">Ir a la pregunta</a>
      <main className="workspace">
        <header className="page-header">
          <p className="eyebrow">DOCUMENTACIÓN · MARKDOWN · LOCAL</p>
          <h1>Docvernia</h1>
          <p className="intro">Tu documentación, a un paso de la pregunta.</p>
          <p className="connection-note">
            {connectionNote ?? 'Pantalla preparada para conexión local. No se comprueban servicios ni se envían preguntas automáticamente.'}
          </p>
        </header>

        <section aria-labelledby="system-heading" className="system-panel">
          <h2 id="system-heading">Estado del entorno</h2>
          <div className="status-grid" aria-live="polite" aria-atomic="true">
            <article className="status-card" data-state={state.ollama}>
              <h3>Ollama</h3>
              <p className="status-label">{ollama[0]}</p>
              <p>{ollama[1]}</p>
            </article>
            <article className="status-card" data-state={state.index}>
              <h3>Índice de documentos</h3>
              <p className="status-label">{index[0]}</p>
              <p>{index[1]}</p>
            </article>
          </div>
          {onRefresh && <button type="button" className="refresh-status" aria-disabled={refreshing}
            onClick={() => { if (!refreshing) onRefresh() }}>
            {refreshing ? 'Comprobando estado…' : 'Actualizar estado'}
          </button>}
          {onRefresh && <p role="status" aria-atomic="true" className="field-help">
            {refreshing ? 'Consultando metadatos locales. No se cargan modelos.' : 'Comprobación finalizada. Los metadatos no garantizan compatibilidad vectorial ni inferencia.'}
          </p>}
        </section>

        <section className="question-panel" aria-labelledby="question-heading">
          <h2 id="question-heading">Pregunta a tu documentación</h2>
          <form onSubmit={(event) => { void submit(event) }} aria-busy={pending} autoComplete="off">
            <label htmlFor="question">Tu pregunta</label>
            <p id="question-help" className="field-help">
              Escribe con tus palabras. Enter añade una línea; Tab lleva al botón.
            </p>
            <textarea
              id="question"
              autoComplete="off"
              ref={input}
              value={question}
              onChange={(event) => {
                if (busy.current) return
                setQuestion(event.target.value)
                setResult(null)
                setRequest('idle')
              }}
              rows={5}
              maxLength={MAX_QUESTION_CHARACTERS * 2}
              disabled={pending}
              spellCheck
              aria-describedby="question-help question-count question-validation submission-block"
              aria-invalid={Boolean(question && problem)}
              placeholder="Por ejemplo: ¿qué requisitos de instalación describe el proyecto?"
            />
            <div className="field-meta">
              <p id="question-validation">{question && problem ? problem : ''}</p>
              <p id="question-count">{Array.from(question).length} / {MAX_QUESTION_CHARACTERS}</p>
            </div>
            <p id="submission-block" className="blocked-reason">{blocked}</p>
            <button ref={button} type="submit" disabled={pending || Boolean(problem) || Boolean(blocked)}>
              {pending ? 'Consultando…' : 'Preguntar'}
            </button>
          </form>
          <p id="request-status" role="status" aria-atomic="true" className="request-status">
            {pending && <span className="activity-dot" aria-hidden="true" />}
            {pending ? 'Consulta en curso. Espera antes de volver a enviar.' : result ? 'Respuesta disponible. Consulta la respuesta y sus fuentes a continuación.' : 'Sin solicitud en curso.'}
          </p>
          <div role="alert" className="request-error">
            {request === 'error' ? 'No se pudo completar la solicitud. Tu pregunta se conserva; puedes reintentarlo. Si el servicio está ocupado, espera; comprueba el estado antes de reintentar.' : ''}
          </div>
        </section>
        {result && <AnswerView result={result} />}
        <footer>
          <p>Los estados no garantizan compatibilidad ni calidad de las respuestas.</p>
          <p>La pantalla no persiste tu pregunta. No hay indexación desde esta pantalla.</p>
        </footer>
      </main>
    </>
  )
}
