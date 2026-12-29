import type { SequenceDocument } from '../base/sequenceAssembly'
import { lengthText } from '../base/sequenceTime'
import { useDesk } from '../desk/sequenceDesk'
import { hasPictures } from './changePictures'
import { describeOperation } from './operationNames'
import type { Changes } from './useChanges'
import './changes.css'

/** What was changed and not saved yet. It is there in every area while something waits, so no change is forgotten behind a tab. */
export default function PendingChanges({ changes, basis, onReload }: { changes: Changes; basis: SequenceDocument; onReload: () => Promise<void> }) {
  const desk = useDesk()
  const { operations, preview, busy, error, refused } = changes
  const waiting = operations.length
  if (!waiting && !busy && !error) return <div id="sequence-batch" tabIndex={-1} className="visually-hidden" />
  const documents = preview ? [preview.result.document, basis] : [basis]
  return <section className="pending-changes" id="sequence-batch" tabIndex={-1} aria-label="Mudanças que ainda não foram gravadas">
    {waiting > 0 && <>
      <strong>{waiting === 1 ? '1 mudança espera' : `${waiting} mudanças esperam`}</strong>
      <ol>
        {operations.map((operation, index) => {
          const text = describeOperation(operation, documents)
          return <li key={index} data-refused={operation === refused || undefined}>
            <span title={text}>{text}</span>
            <button type="button" disabled={Boolean(busy)} aria-label={`Tirar a mudança ${index + 1}: ${text}`} onClick={() => changes.remove(index)}>×</button>
          </li>
        })}
      </ol>
    </>}
    {error ? <div className="pending-error"><p role="alert">{error}</p>
      <button type="button" className="secondary" disabled={Boolean(busy)} onClick={() => void onReload()}>Recarregar as versões</button></div>
      : <p role="status">{busy === 'preview' ? 'Vendo como fica…' : busy === 'apply' ? 'Gravando a versão…' : preview ? differenceText(preview.result.diff) : ''}</p>}
    {!!preview?.result.warnings?.length && <ul aria-label="Avisos do texto" className="pending-warnings">
      {preview.result.warnings.map((warning, index) => <li key={index}>{warning.message}</li>)}
    </ul>}
    {waiting > 0 && <div className="pending-actions">
      {changes.room < 1 && !busy && operations[0].op !== 'undo' && <p>Chegou a 50 mudanças, o máximo de uma vez. Aplique para continuar.</p>}
      {preview && hasPictures(preview.result, operations) && <button type="button" className="secondary" aria-pressed={desk.changes} onClick={() => desk.showChanges(!desk.changes)}>
        {desk.changes ? 'Voltar ao vídeo' : 'Ver como fica'}</button>}
      <label>Nome desta versão<input value={changes.name} maxLength={120} disabled={busy === 'apply'} onChange={event => changes.setName(event.target.value)} /></label>
      <button type="button" className="primary" disabled={Boolean(busy) || refused !== null || !preview || !changes.name.trim()} onClick={() => void changes.apply()}>Aplicar</button>
    </div>}
  </section>
}

function differenceText({ beforeFrames, afterFrames, segments, tracks }: NonNullable<Changes['preview']>['result']['diff']) {
  const count = (many: number, one: string, more: string) => many ? [`${many} ${many === 1 ? one : more}`] : []
  return [beforeFrames === afterFrames ? `A duração continua em ${lengthText(afterFrames)}` : `De ${lengthText(beforeFrames)} para ${lengthText(afterFrames)}`,
    ...count(segments.added.length, 'trecho a mais', 'trechos a mais'), ...count(segments.changed.length, 'trecho mudou', 'trechos mudaram'),
    ...count(segments.removed.length, 'trecho sai', 'trechos saem'), ...count(tracks.changed.length, 'faixa mudou', 'faixas mudaram')].join(' · ')
}
