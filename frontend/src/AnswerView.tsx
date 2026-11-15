import Markdown from 'react-markdown'
import type { Answer } from './answerState'
import { safeLink } from './answerState'

const ELEMENTS = ['p', 'em', 'strong', 'blockquote', 'ul', 'ol', 'li', 'code', 'pre', 'a',
  'br', 'hr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']

export default function AnswerView({ result }: { result: Answer }) {
  return (
    <section className="answer-panel" aria-labelledby="answer-heading">
      <h2 id="answer-heading">{result.status === 'answered' ? 'Answer' : 'Insufficient information'}</h2>
      <div className="answer-markdown">
        <Markdown skipHtml allowedElements={ELEMENTS} urlTransform={safeLink} components={{
          // No raw HTML/plugins, remote images, arbitrary attributes or executable code blocks.
          h1: 'h3', h2: 'h3',
          a: ({ href, children }) => {
            const url = href ? safeLink(href) : undefined
            return url ? <a href={url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
              {children}<span className="sr-only"> (external link, opens in a new tab)</span>
            </a> : <span>{children}</span>
          },
        }}>{result.answer}</Markdown>
      </div>
      <p className="answer-meta">{result.elapsed_ms} ms · LLM: {result.models_used.llm ?? 'Not used'}
        {' · '}Embeddings: {result.models_used.embedding}</p>
      <h3>Cited sources</h3>
      <p>Numbered in the order returned, one per fragment. A valid citation does not prove that the text is supported.</p>
      {result.sources.length === 0 ? <p>No cited sources.</p> : (
        <ol className="sources">
          {result.sources.map((source, index) => (
            <li key={source.chunk_id}>
              <details data-source-id={source.chunk_id}>
                <summary>
                  [{index + 1}] {source.path} · {source.heading || 'No section'}
                  {' · '}Lines {source.start_line}–{source.end_line}
                </summary>
                <dl>
                  <dt>Path</dt><dd>{source.path}</dd>
                  <dt>Section</dt><dd>{source.heading || 'No section'}</dd>
                  <dt>Lines</dt><dd>{source.start_line}–{source.end_line}</dd>
                  <dt>Fragment ID</dt><dd>{source.chunk_id}</dd>
                </dl>
                <pre className="source-snippet"><code>{source.text}</code></pre>
              </details>
            </li>
          ))}
        </ol>
      )}
      <p className="field-help">Paths are text, not links to files. Opening a source shows only
        the returned fragment, without downloading documents or running their content. External links
        are optional and their destination has not been verified.</p>
    </section>
  )
}
