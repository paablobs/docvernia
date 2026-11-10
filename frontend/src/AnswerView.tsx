import Markdown from 'react-markdown'
import type { Answer } from './answerState'
import { safeLink } from './answerState'

const ELEMENTS = ['p', 'em', 'strong', 'blockquote', 'ul', 'ol', 'li', 'code', 'pre', 'a',
  'br', 'hr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']

export default function AnswerView({ result }: { result: Answer }) {
  return (
    <section className="answer-panel" aria-labelledby="answer-heading">
      <h2 id="answer-heading">{result.status === 'answered' ? 'Respuesta' : 'Información insuficiente'}</h2>
      <div className="answer-markdown">
        <Markdown skipHtml allowedElements={ELEMENTS} urlTransform={safeLink} components={{
          // No raw HTML/plugins, remote images, arbitrary attributes or executable code blocks.
          h1: 'h3', h2: 'h3',
          a: ({ href, children }) => {
            const url = href ? safeLink(href) : undefined
            return url ? <a href={url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
              {children}<span className="sr-only"> (enlace externo, abre otra pestaña)</span>
            </a> : <span>{children}</span>
          },
        }}>{result.answer}</Markdown>
      </div>
      <p className="answer-meta">{result.elapsed_ms} ms · LLM: {result.models_used.llm ?? 'No utilizado'}
        {' · '}Embeddings: {result.models_used.embedding}</p>
      <h3>Fuentes citadas</h3>
      <p>Numeración en el orden devuelto, una por fragmento. Una cita válida no demuestra que el texto esté respaldado.</p>
      {result.sources.length === 0 ? <p>No hay fuentes citadas.</p> : (
        <ol className="sources">
          {result.sources.map((source, index) => (
            <li key={source.chunk_id}>
              <details data-source-id={source.chunk_id}>
                <summary>
                  [{index + 1}] {source.path} · {source.heading || 'Sin sección'}
                  {' · '}Líneas {source.start_line}–{source.end_line}
                </summary>
                <dl>
                  <dt>Ruta</dt><dd>{source.path}</dd>
                  <dt>Sección</dt><dd>{source.heading || 'Sin sección'}</dd>
                  <dt>Líneas</dt><dd>{source.start_line}–{source.end_line}</dd>
                  <dt>ID del fragmento</dt><dd>{source.chunk_id}</dd>
                </dl>
                <pre className="source-snippet"><code>{source.text}</code></pre>
              </details>
            </li>
          ))}
        </ol>
      )}
      <p className="field-help">Las rutas son texto, no enlaces a archivos. Abrir una fuente muestra solo
        el fragmento devuelto, sin descargar documentos ni ejecutar su contenido. Los enlaces externos
        son opcionales y su destino no ha sido verificado.</p>
    </section>
  )
}
