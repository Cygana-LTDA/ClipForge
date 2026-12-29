import { useEffect, useState } from 'react'
import { compactSeconds, productionMediaError } from '../../shared/productionMediaApi'
import { narrationAudio, readNarrationTakes } from './productionNarrationApi'
import type { NarrationGeneration, NarrationParagraphTakes, NarrationRevision } from './productionNarrationApi'
import { takeChoices } from './takeChoices'
import type { TakeChoice } from './takeChoices'

/**
 * The takes of each stretch (docs/index.html#animacao-voz): go back to one, or make another with a seed. The other
 * stretches keep their audio, and the revision that has the choice is a new one.
 */
export default function NarrationTakes({ projectId, revision, seeds, disabled, onGenerate }: {
  projectId: string; revision: NarrationRevision; seeds: boolean; disabled: boolean; onGenerate: (generation: NarrationGeneration) => void
}) {
  const [open, setOpen] = useState(false)
  const [paragraphs, setParagraphs] = useState<NarrationParagraphTakes[]>()
  const [error, setError] = useState('')
  const [chosen, setChosen] = useState<Record<string, TakeChoice>>({})
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    readNarrationTakes(projectId, revision.id, controller.signal).then(setParagraphs, (failure: unknown) => {
      if (!controller.signal.aborted) setError(productionMediaError(failure))
    })
    return () => controller.abort()
  }, [open, projectId, revision.id])

  function choose(paragraphId: string, choice?: TakeChoice) {
    setChosen(current => {
      const next = { ...current }
      if (choice) next[paragraphId] = choice
      else delete next[paragraphId]
      return next
    })
  }
  const count = Object.keys(chosen).length

  return <details className="production-media-collapse" onToggle={event => { setOpen(event.currentTarget.open); setError('') }}>
    <summary>Tomadas de cada trecho</summary>
    {error ? <p role="alert" className="production-feedback is-error">{error}</p> : !paragraphs ? <p role="status">Consultando tomadas…</p> : <div className="production-form">
      <p className="production-media-metadata">Troque só o trecho que não ficou bom. Os outros continuam com o mesmo som.</p>
      <ol className="production-media-list">{paragraphs.map(paragraph => {
        const choice = chosen[paragraph.paragraphId]
        return <li key={paragraph.paragraphId} className="production-media-item">
          <fieldset className="production-media-choices" disabled={disabled}>
            <legend>Trecho {paragraph.number} · {paragraph.text}</legend>
            {paragraph.takes.map((take, i) => <div key={take.segmentId}>
              <label><input type="radio" name={`take-${paragraph.paragraphId}`} checked={choice ? choice.segmentId === take.segmentId : take.current}
                onChange={() => choose(paragraph.paragraphId, take.current ? undefined : { segmentId: take.segmentId })} />
                <span>Tomada {i + 1}{take.current && ' (em uso)'} · revisão {take.revisionNumber}{take.seed != null && ` · seed ${take.seed}`} · {compactSeconds(take.durationMilliseconds)}
                  {take.review?.decision === 'rejected' && ' · rejeitada'}{take.review?.decision === 'approved' && ' · aprovada'}</span></label>
              <audio controls preload="none" src={narrationAudio(projectId, take.revisionId, take.segmentId)} aria-label={`Trecho ${paragraph.number}, tomada ${i + 1}`} />
            </div>)}
            {/* A voice without a seed says the same text always the same way. */}
            {seeds && <label><input type="radio" name={`take-${paragraph.paragraphId}`} checked={!!choice && !choice.segmentId} onChange={() => choose(paragraph.paragraphId, { seed: '' })} />
              <span>Gerar outra tomada</span></label>}
            {choice && !choice.segmentId && <label>Seed (opcional)<input type="number" min={0} max={2147483647} step={1} value={choice.seed}
              onChange={event => choose(paragraph.paragraphId, { seed: event.target.value })} /></label>}
          </fieldset>
        </li>
      })}</ol>
      <button type="button" className="production-button is-primary production-media-fit" disabled={disabled || !count} onClick={() => onGenerate({
        scriptRevisionId: revision.scriptRevisionId, profileId: revision.profileId, expectedRevisionId: revision.id, ...takeChoices(chosen),
      })}>{count ? `Criar revisão com ${count} trecho(s) trocado(s)` : 'Escolha um trecho para trocar'}</button>
    </div>}
  </details>
}
