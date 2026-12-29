import type { SequenceDocument } from '../base/sequenceAssembly'
import { lengthText } from '../base/sequenceTime'
import { useDesk } from '../desk/sequenceDesk'
import { hasPictures } from './changePictures'
import LeaveQuestion from './LeaveQuestion'
import type { Changes } from './useChanges'
import { describeChange, most } from './waitingChanges'
import './changes.css'

/** What was changed and not saved yet. It is there in every area while something waits, so no change is forgotten behind a tab. */
export default function PendingChanges({ changes, basis, onReload }: { changes: Changes; basis: SequenceDocument; onReload: () => Promise<void> }) {
  const desk = useDesk()
  const { list, operations, preview, busy, failure, refused } = changes
  const shows = list.length > 0 || busy || failure
  const documents = preview ? [preview.result.document, basis] : [basis]
  // Always the same element: the keyboard goes to it when a change is made, and would be lost if it gave its place to another.
  return <section className={shows ? 'pending-changes' : 'visually-hidden'} id="sequence-batch" tabIndex={-1} aria-label="Mudanças que ainda não foram gravadas">
    {shows && <>
      {list.length > 0 && <>
        <strong>{list.length === 1 ? '1 mudança espera' : `${list.length} mudanças esperam`}</strong>
        <ol>
          {list.map((change, index) => {
            const text = describeChange(change, documents)
            return <li key={change.id} data-refused={change.id === refused || undefined}>
              <span title={text}>{text}</span>
              <button type="button" disabled={Boolean(busy)} aria-label={`Tirar a mudança ${index + 1}: ${text}`} onClick={() => changes.remove(change.id)}>×</button>
            </li>
          })}
        </ol>
      </>}
      {failure ? <div className="pending-error">
        <p role="alert">{failure.message}{failure.again === 'preview' && ' A linha do tempo ainda não mostra esta lista.'}</p>
        {failure.again && <button type="button" className="secondary" disabled={Boolean(busy)} onClick={() => changes.again()}>Tentar de novo</button>}
        {failure.refusal && <button type="button" className="secondary" disabled={Boolean(busy)} onClick={() => void onReload()}>Recarregar as versões</button>}
      </div> : <p role="status">{busy === 'preview' ? 'Vendo como fica…' : busy === 'apply' ? 'Gravando a versão…' : preview ? differenceText(preview.result.diff) : ''}</p>}
      {!!preview?.result.warnings?.length && <ul aria-label="Avisos do texto" className="pending-warnings">
        {preview.result.warnings.map((warning, index) => <li key={index}>{warning.message}</li>)}
      </ul>}
      {list.length > 0 && <div className="pending-actions">
        {changes.room < 1 && !busy && <p>Chegou a {most} mudanças, o máximo de uma vez. Aplique para continuar.</p>}
        {preview && hasPictures(preview.result, operations) && <button type="button" className="secondary" aria-pressed={desk.changes} onClick={() => desk.showChanges(!desk.changes)}>
          {desk.changes ? 'Voltar ao vídeo' : 'Ver como fica'}</button>}
        <label>Nome desta versão<input value={changes.name} maxLength={120} disabled={busy === 'apply'} onChange={event => changes.setName(event.target.value)} /></label>
        <button type="button" className="primary" disabled={!changes.ready} onClick={() => void changes.apply()}>Aplicar</button>
      </div>}
    </>}
    {changes.question && <LeaveQuestion changes={changes} question={changes.question} />}
  </section>
}

function differenceText({ beforeFrames, afterFrames, segments, tracks }: NonNullable<Changes['preview']>['result']['diff']) {
  const count = (many: number, one: string, more: string) => many ? [`${many} ${many === 1 ? one : more}`] : []
  return [beforeFrames === afterFrames ? `A duração continua em ${lengthText(afterFrames)}` : `De ${lengthText(beforeFrames)} para ${lengthText(afterFrames)}`,
    ...count(segments.added.length, 'trecho a mais', 'trechos a mais'), ...count(segments.changed.length, 'trecho mudou', 'trechos mudaram'),
    ...count(segments.removed.length, 'trecho sai', 'trechos saem'), ...count(tracks.changed.length, 'faixa mudou', 'faixas mudaram')].join(' · ')
}
