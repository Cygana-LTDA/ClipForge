import { useEffect, useState } from 'react'
import { listOpportunities } from '../opportunities/opportunityApi'
import type { Opportunity } from '../opportunities/opportunityApi'
import { modes, radarRequest } from '../radar/radarApi'
import type { IdeaEntry, Workspace } from '../radar/radarApi'

const sourceLabel = { manual: 'Manual', google_trends: 'Google Trends', vidiq: 'vidIQ' }

export default function PlanningSuggestions({ disabled, onOpportunity, onRadar }: {
  disabled: boolean; onOpportunity: (item: Opportunity) => void; onRadar: (item: IdeaEntry) => void;
}) {
  const [source, setSource] = useState<'opportunity' | 'radar'>('opportunity')
  const [open, setOpen] = useState(false)
  const [opportunities, setOpportunities] = useState<Opportunity[]>()
  const [ideas, setIdeas] = useState<IdeaEntry[]>()
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!open || (source === 'opportunity' ? opportunities : ideas)) return
    const controller = new AbortController()
    async function load() {
      try {
        if (source === 'opportunity') {
          const result = await listOpportunities(new URLSearchParams({ limit: '50' }), controller.signal)
          if (!controller.signal.aborted) setOpportunities(result.items.filter(item => item.status !== 'rejected').slice(0, 8))
        } else {
          const result = await radarRequest<Workspace>('', { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12_000)]) })
          if (!controller.signal.aborted) setIdeas(result.ideas.filter(item => item.status === 'suggested').slice(0, 8))
        }
      } catch (failure) {
        if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : 'Não foi possível consultar sugestões.')
      }
    }
    void load()
    return () => controller.abort()
  }, [source, open, opportunities, ideas, attempt])

  const data = source === 'opportunity' ? opportunities : ideas
  return <details className="production-panel planning-suggestions" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Sugestões de pauta</summary>
    <div className="production-actions" role="group" aria-label="Origem das sugestões">
      <button type="button" className="production-button" aria-pressed={source === 'opportunity'} onClick={() => { setError(''); setSource('opportunity') }}>Oportunidades</button>
      <button type="button" className="production-button" aria-pressed={source === 'radar'} onClick={() => { setError(''); setSource('radar') }}>Radar de Conteúdo</button>
    </div>
    {error && <p role="alert">{error} <button type="button" className="production-button" onClick={() => { setError(''); setAttempt(value => value + 1) }}>Tentar novamente</button></p>}
    {!data && !error && open && <p role="status">Consultando sugestões…</p>}
    {data?.length === 0 && <p>Esta fonte ainda não tem sugestões disponíveis.</p>}
    {source === 'opportunity' && !!opportunities?.length && <ul className="planning-suggestion-list">
      {opportunities.map(item => <li key={item.id}>
        <div><a href={'/production/opportunities/' + encodeURIComponent(item.id)}>{item.term}</a>
          <p>{sourceLabel[item.source]}{item.latestObservation.rank.signals.length > 0 && ' · ' + item.latestObservation.rank.score + '/100'}</p></div>
        <button type="button" className="production-button" disabled={disabled} onClick={() => onOpportunity(item)}>Usar este tema</button>
      </li>)}
    </ul>}
    {source === 'radar' && !!ideas?.length && <ul className="planning-suggestion-list">
      {ideas.map(entry => <li key={entry.mode + '/' + entry.key}>
        <div><strong>{entry.idea.title}</strong><p>{modes[entry.mode]} · {entry.score}/100 · {entry.idea.rationale}</p></div>
        <button type="button" className="production-button" disabled={disabled} onClick={() => onRadar(entry)}>Usar esta ideia</button>
      </li>)}
    </ul>}
  </details>
}
