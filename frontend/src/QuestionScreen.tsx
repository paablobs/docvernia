import { useEffect, useRef, useState } from 'react'
import AnswerView from './AnswerView'
import { validateAnswer } from './answerState'
import type { Answer } from './answerState'
import type { FormEvent } from 'react'
import { MAX_QUESTION_CHARACTERS, questionProblem, submissionBlock } from './screenState'
import type { IndexState, OllamaState, ScreenState } from './screenState'

const OLLAMA_COPY: Record<OllamaState, [string, string]> = {
  unknown: ['Not checked', 'Ollama has not been queried yet.'],
  checking: ['Checking', 'Querying the Ollama status…'],
  available: ['Models present', 'Their presence does not prove that inference works.'],
  unavailable: ['Unavailable', 'Ollama cannot be reached. Check the local service.'],
  'missing-model': ['Model missing', 'Check the configured models from the terminal.'],
  error: ['Status error', 'Ollama could not be checked. Its availability is not assumed.'],
}

const INDEX_COPY: Record<IndexState, [string, string]> = {
  unknown: ['Not checked', 'The index has not been queried yet.'],
  checking: ['Checking', 'Querying the index status…'],
  available: ['Catalog available', 'Vector compatibility must still be checked when querying.'],
  missing: ['Index missing', 'Index the Markdown files from the terminal, with the API stopped.'],
  empty: ['Index empty', 'There are no indexed documents. Check the corpus from the terminal.'],
  busy: ['Index busy', 'Wait and refresh the status before querying.'],
  error: ['Index error', 'The index could not be validated. Check its state before querying.'],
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
      <a className="skip-link" href="#question">Skip to the question</a>
      <main className="workspace">
        <header className="page-header">
          <p className="eyebrow">DOCUMENTATION · MARKDOWN · LOCAL</p>
          <h1>Docvernia</h1>
          <p className="intro">Your documentation, one question away.</p>
          <p className="connection-note">
            {connectionNote ?? 'Screen ready for a local connection. No services are checked and no questions are sent automatically.'}
          </p>
        </header>

        <section aria-labelledby="system-heading" className="system-panel">
          <h2 id="system-heading">Environment status</h2>
          <div className="status-grid" aria-live="polite" aria-atomic="true">
            <article className="status-card" data-state={state.ollama}>
              <h3>Ollama</h3>
              <p className="status-label">{ollama[0]}</p>
              <p>{ollama[1]}</p>
            </article>
            <article className="status-card" data-state={state.index}>
              <h3>Document index</h3>
              <p className="status-label">{index[0]}</p>
              <p>{index[1]}</p>
            </article>
          </div>
          {onRefresh && <button type="button" className="refresh-status" aria-disabled={refreshing}
            onClick={() => { if (!refreshing) onRefresh() }}>
            {refreshing ? 'Checking status…' : 'Refresh status'}
          </button>}
          {onRefresh && <p role="status" aria-atomic="true" className="field-help">
            {refreshing ? 'Querying local metadata. No models are loaded.' : 'Check finished. Metadata does not guarantee vector compatibility or inference.'}
          </p>}
        </section>

        <section className="question-panel" aria-labelledby="question-heading">
          <h2 id="question-heading">Ask your documentation</h2>
          <form onSubmit={(event) => { void submit(event) }} aria-busy={pending} autoComplete="off">
            <label htmlFor="question">Your question</label>
            <p id="question-help" className="field-help">
              Write in your own words. Enter adds a line; Tab moves to the button.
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
              placeholder="For example: what installation requirements does the project describe?"
            />
            <div className="field-meta">
              <p id="question-validation">{question && problem ? problem : ''}</p>
              <p id="question-count">{Array.from(question).length} / {MAX_QUESTION_CHARACTERS}</p>
            </div>
            <p id="submission-block" className="blocked-reason">{blocked}</p>
            <button ref={button} type="submit" disabled={pending || Boolean(problem) || Boolean(blocked)}>
              {pending ? 'Querying…' : 'Ask'}
            </button>
          </form>
          <p id="request-status" role="status" aria-atomic="true" className="request-status">
            {pending && <span className="activity-dot" aria-hidden="true" />}
            {pending ? 'Query in progress. Wait before sending again.' : result ? 'Answer available. See the answer and its sources below.' : 'No request in progress.'}
          </p>
          <div role="alert" className="request-error">
            {request === 'error' ? 'The request could not be completed. Your question is kept; you can retry. If the service is busy, wait; check the status before retrying.' : ''}
          </div>
        </section>
        {result && <AnswerView result={result} />}
        <footer>
          <p>Statuses do not guarantee compatibility or answer quality.</p>
          <p>This screen does not persist your question. There is no indexing from this screen.</p>
        </footer>
      </main>
    </>
  )
}
