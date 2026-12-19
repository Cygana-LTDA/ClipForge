import { useState } from 'react'

/**
 * Approval checkpoints of docs/index.html#animacao-studio (roteiro, voz, primeiro
 * corte, final). The API has no approval route yet, so these are LOCAL markers
 * kept in this browser's localStorage, per project, with the revision they
 * refer to. They are a review aid: they do not gate renders and approving a
 * piece never authorizes publication.
 */

type State = 'pending' | 'approved' | 'changes'
type Mark = { state: State; revision: number | null; at: string }

const steps = [
  { id: 'script', label: 'Roteiro' },
  { id: 'voice', label: 'Voz' },
  { id: 'first-cut', label: 'Primeiro corte' },
  { id: 'final', label: 'Final' },
] as const

const stateLabels: Record<State, string> = { pending: 'Pendente', approved: 'Aprovado', changes: 'Pedir ajustes' }

const storageKey = (projectId: string) => 'clipforge.animation.checkpoints.' + projectId

function read(projectId: string): Record<string, Mark> {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(storageKey(projectId)) ?? '{}')
    return typeof value === 'object' && value !== null ? value as Record<string, Mark> : {}
  } catch {
    return {}
  }
}

export default function Checkpoints({ projectId, revisionNumber }: { projectId: string; revisionNumber: number | null }) {
  const [marks, setMarks] = useState(() => read(projectId))

  function set(step: string, state: State) {
    const next = { ...marks, [step]: { state, revision: revisionNumber, at: new Date().toISOString() } }
    setMarks(next)
    try { localStorage.setItem(storageKey(projectId), JSON.stringify(next)) } catch { /* storage full or blocked: the marker stays for this session only */ }
  }

  return <section className="animation-panel" aria-labelledby="animation-checkpoints-title">
    <h2 id="animation-checkpoints-title">Pontos de aprovação</h2>
    <p className="animation-muted">Marcadores locais deste navegador. Não bloqueiam o render e aprovar não autoriza publicar.</p>
    <ul className="animation-checkpoints">
      {steps.map(step => {
        const mark = marks[step.id]
        return <li key={step.id} data-state={mark?.state ?? 'pending'}>
          <label>{step.label}
            <select value={mark?.state ?? 'pending'} onChange={event => set(step.id, event.target.value as State)}>
              {(Object.keys(stateLabels) as State[]).map(state => <option key={state} value={state}>{stateLabels[state]}</option>)}
            </select>
          </label>
          {mark && mark.state !== 'pending' && <span className="animation-muted">
            {mark.revision ? 'revisão ' + mark.revision + ' · ' : ''}{new Date(mark.at).toLocaleString('pt-BR')}
          </span>}
        </li>
      })}
    </ul>
  </section>
}
