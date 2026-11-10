import { useEffect, useRef, useState } from 'react'
import QuestionScreen from './QuestionScreen'
import { ask, CHECKING, loadStatus, STATUS_FAILED } from './apiClient'
import type { ScreenState } from './screenState'

export default function App() {
  const [state, setState] = useState<ScreenState>(CHECKING)
  const [refreshId, setRefreshId] = useState(0)
  const [checking, setChecking] = useState(true)
  const inFlight = useRef(true)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    void loadStatus(controller.signal).then(
      (value) => { if (active) setState(value) },
      () => { if (active) setState(STATUS_FAILED) },
    ).finally(() => { if (active) { inFlight.current = false; setChecking(false) } })
    return () => { active = false; controller.abort() }
  }, [refreshId])

  function refresh() {
    if (inFlight.current) return
    inFlight.current = true
    setChecking(true)
    setState(CHECKING)
    setRefreshId((value) => value + 1)
  }

  return <QuestionScreen state={state} onSubmit={ask} onRefresh={refresh} refreshing={checking}
    connectionNote="API local: http://127.0.0.1:8000. Solo se consultan metadatos al abrir o actualizar el estado. Las preguntas se envían únicamente al pulsar Preguntar; las comprobaciones completas se realizan al consultar." />
}
