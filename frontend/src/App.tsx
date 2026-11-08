import QuestionScreen from './QuestionScreen'
import type { ScreenState } from './screenState'

const DISCONNECTED: ScreenState = {
  ollama: 'unknown',
  index: 'unknown',
  availability: { ready: false, reason: 'La conexión con la API está pendiente.' },
}

export default function App() {
  return <QuestionScreen state={DISCONNECTED} />
}
