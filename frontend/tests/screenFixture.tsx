import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import QuestionScreen from '../src/QuestionScreen'
import type { ScreenState } from '../src/screenState'
import type { Answer } from '../src/answerState'
import '../src/styles.css'

declare global {
  interface Window {
    screenFixture: {
      configure: (state: ScreenState, connected?: boolean) => void
      resolve: (value?: unknown) => void
      reject: () => void
      syncFailure: boolean
      questions: string[]
    }
  }
}

let resolve: (value?: unknown) => void = () => { throw new Error('No pending fixture request') }
let reject: () => void = () => { throw new Error('No pending fixture request') }

export default function Fixture() {
  const [state, setState] = useState<ScreenState>({
    ollama: 'available', index: 'available', availability: { ready: true },
  })
  const [connected, setConnected] = useState(true)
  // Exposed by this test-only HTML entry, never imported by the published application.
  useEffect(() => {
    window.screenFixture = {
      configure: (next, enabled = true) => { setState(next); setConnected(enabled) },
      resolve: (value) => resolve(value),
      reject: () => reject(),
      syncFailure: false,
      questions: [],
    }
  }, [])

  function submit(question: string): Promise<Answer | void> {
    window.screenFixture.questions.push(question)
    if (window.screenFixture.syncFailure) throw new Error('SECRET_SYNC_FAILURE')
    return new Promise((yes, no) => {
      resolve = (value) => yes(value as Answer | void)
      reject = () => no(new Error('SECRET_PROVIDER <img src=x onerror=alert(1)>'))
    })
  }

  return <QuestionScreen state={state} onSubmit={connected ? submit : undefined} />
}

const root = document.getElementById('root')
if (!root) throw new Error('Missing fixture root')
createRoot(root).render(<Fixture />)
