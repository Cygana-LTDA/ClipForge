import { useEffect, useRef, useState } from 'react'
import { listOpportunities, readOpportunity } from '../opportunities/opportunityApi'
import type { Opportunity } from '../opportunities/opportunityApi'

const decisionLabels = { pending_review: 'Pendente', approved: 'Aprovada', rejected: 'Rejeitada' }

export default function PlanningOpportunityPicker({ value, onChange }: {
  value: string | null
  onChange: (value: string | null) => void
}) {
  const [selected, setSelected] = useState<Opportunity>()
  const [term, setTerm] = useState('')
  const [results, setResults] = useState<Opportunity[]>()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const pendingSearch = useRef<AbortController | null>(null)

  useEffect(() => {
    if (!value) return
    const controller = new AbortController()
    void readOpportunity(value, controller.signal).then(result => {
      if (!controller.signal.aborted) setSelected(result.opportunity)
    }).catch(() => {
      if (!controller.signal.aborted) setSelected(undefined)
    })
    return () => controller.abort()
  }, [value])

  useEffect(() => () => pendingSearch.current?.abort(), [])

  async function search() {
    pendingSearch.current?.abort()
    const controller = new AbortController()
    pendingSearch.current = controller
    setLoading(true)
    setError('')
    setResults(undefined)
    try {
      const query = new URLSearchParams({ search: term.trim(), limit: '20' })
      const result = await listOpportunities(query, controller.signal)
      if (!controller.signal.aborted) setResults(result.items)
    } catch {
      if (!controller.signal.aborted) setError('As oportunidades estão indisponíveis. Você ainda pode trabalhar com uma pauta manual.')
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  return <div className="planning-span planning-opportunity">
    <h3>Oportunidade vinculada</h3>
    <div className="production-actions planning-opportunity-current">
      <span>{value ? selected?.id === value ? selected.term : value : 'Nenhuma oportunidade vinculada'}</span>
      {value && <button className="production-button" type="button" onClick={() => onChange(null)}>Remover vínculo</button>}
    </div>
    <details className="planning-collapse">
      <summary>Buscar oportunidade</summary>
      <div className="planning-opportunity-search">
        <label>Tema da oportunidade<input type="search" value={term} maxLength={160} onChange={event => setTerm(event.target.value)} onKeyDown={event => {
          if (event.key === 'Enter') { event.preventDefault(); void search() }
        }} /></label>
        <button className="production-button" type="button" onClick={() => void search()} disabled={loading}>Buscar</button>
      </div>
      {error && <p className="planning-inline-error" role="alert">{error}</p>}
      {loading && <p role="status">Buscando oportunidades…</p>}
      {results?.length === 0 && <p role="status">Nenhuma oportunidade encontrada.</p>}
      {!!results?.length && <ul className="production-list planning-opportunity-options">
        {results.map(item => <li key={item.id}>
          <div><strong>{item.term}</strong><span>{decisionLabels[item.status]}</span></div>
          <button className="production-button" type="button" disabled={value === item.id} aria-label={`Vincular ${item.term}`} onClick={() => {
            setSelected(item)
            onChange(item.id)
          }}>Vincular</button>
        </li>)}
      </ul>}
      <a className="planning-inline-link" href="/production/opportunities">Abrir oportunidades</a>
    </details>
  </div>
}
