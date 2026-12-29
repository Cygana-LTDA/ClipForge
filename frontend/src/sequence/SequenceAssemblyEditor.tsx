import { useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { readLocation } from '../shared/navigation'
import { isRefusal, request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import { editorClientHeader } from '../shared/editorActivity'
import type { RecordActivity } from '../shared/editorActivity'
import { zoomNames } from './base/sequenceAssembly'
import type { AssemblyResult, CaptionLayout, Operation, SequenceDocument, SequenceRevision } from './base/sequenceAssembly'
import { voiceNote } from '../audio/sequence/sequenceVoice'
import { fadeNote } from './finish/sequenceFade'
import SequenceZoomPreview from './framing/SequenceZoomPreview'
import SequenceCaptionPreview from './captions/SequenceCaptionPreview'
import SequenceBrollEditor, { SequenceBrollPreview } from './overlays/SequenceBrollEditor'
import SequenceGraphicsEditor, { SequenceGraphicsPreview } from './overlays/SequenceGraphicsEditor'
import SequenceColorSection from '../color/SequenceColorSection'
import SequenceMusicEditor from '../audio/sequence/SequenceMusicEditor'
import { musicNote } from '../audio/sequence/sequenceMusic'
import { finishingOn } from './base/sequenceFormat'
import { useSequenceScreen } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'
import type { StageCaptionLayout } from './captions/SequenceCaptionReport'
import type { StageReframe } from './framing/SequenceReframeReport'
import type { StagePause } from '../audio/sequence/SequenceAudioFinishing'
import OperationForm from './OperationForm'
import { operationNames as labels } from './operationNames'

export default function SequenceAssemblyEditor({ path, basis, clips, canUndo, capabilities: { value: capabilities, error: capabilitiesError, reload }, onSaved, onReload, onActivity, renderPlan, renderReview }: {
  path: string; basis: SequenceRevision; clips: Clip[]; canUndo: boolean; capabilities: CapabilitiesState
  onSaved: (revisionId: string, from: string) => Promise<void>; onReload: () => Promise<void>
  onActivity: RecordActivity
  renderPlan: (document: SequenceDocument) => ReactNode
  renderReview: (stageCaption: StageCaptionLayout, stageReframe: StageReframe, stagePause: StagePause) => ReactNode
}) {
  const [operations, setOperations] = useState<Operation[]>([])
  const [preview, setPreview] = useState<{ result: AssemblyResult; body: string } | null>(null)
  const [operationName, setOperationName] = useState(basis.revision.name)
  const [busy, setBusy] = useState<'preview' | 'apply' | ''>('')
  const [error, setError] = useState('')
  const [previewFrames, setPreviewFrames] = useState(() => new Map<CaptionLayout, number>())
  const screen = useSequenceScreen()
  const finishing = useMemo(() => capabilities ? finishingOn(screen, capabilities.finishing) : undefined, [capabilities, screen])
  const latest = useRef<{ content: string; requestId: string } | null>(null)
  const draft = preview?.result.document ?? basis.document
  const undoStaged = operations.some(operation => operation.op === 'undo')
  const inserted = new Set(operations.flatMap(operation => operation.op === 'put-broll' ? [operation.id] : []))
  const proposedBroll = preview?.result.document.broll?.items.filter(item => inserted.has(item.id)) ?? []
  const placed = new Set(operations.flatMap(operation => operation.op === 'put-graphics' ? [operation.id] : []))
  const proposedGraphics = preview?.result.document.graphics?.items.filter(item => placed.has(item.id)) ?? []

  /** `steps`: another panel may write its own operations at once, while nothing waits in the batch. The answer is why it was not done. */
  async function send(action: 'preview' | 'apply', steps = operations): Promise<Error | null> {
    const from = readLocation()
    setBusy(action)
    setError('')
    const body = {
      contract: 'clipforge.sequence-operations', version: 1, expectedCurrentRevisionId: basis.revision.id,
      name: operationName.trim(), operations: steps,
    }
    const content = JSON.stringify(body)
    if (latest.current?.content !== content) latest.current = { content, requestId: crypto.randomUUID() }
    const payload = JSON.stringify({ ...body, requestId: latest.current.requestId })
    try {
      const result = await request<AssemblyResult>(`${path}/operations/${action}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...editorClientHeader },
        body: payload,
      })
      if (action === 'preview') setPreview({ result, body: payload })
      else if (result.revision) {
        for (const operation of steps) onActivity('command', operation.op, basis.revision.id)
        await onSaved(result.revision.id, from)
      }
    } catch (reason) {
      if (isRefusal(reason)) onActivity('refusal', `${action}-batch`, basis.revision.id)
      if (steps === operations) setError((reason as Error).message)
      return reason as Error
    }
    finally { setBusy('') }
    return null
  }

  function update(steps: Operation[]) {
    setOperations(steps)
    setPreview(null)
    setError('')
  }

  const stage: StageCaptionLayout = (operation, frame) => {
    if (busy || undoStaged || operations.length >= 50) return false
    setPreviewFrames(previous => new Map(previous).set(operation, frame))
    update([...operations, operation])
    document.getElementById('sequence-batch')?.focus()
    return true
  }

  const stageReframe: StageReframe = operation => {
    if (busy || undoStaged || operations.length >= 50 ||
      operations.some(step => 'segmentId' in step && step.segmentId === operation.segmentId)) return false
    update([...operations, operation])
    document.getElementById('sequence-batch')?.focus()
    return true
  }

  const stagePause: StagePause = proposed => {
    if (busy || operations.length) return false
    update(proposed)
    document.getElementById('sequence-batch')?.focus()
    return true
  }

  return <>
    {renderReview(stage, stageReframe, stagePause)}
    <section className="sequence-assembly" aria-label="Montagem da sequência" id="sequence-batch" tabIndex={-1}>
      <h3>Montagem</h3>
      <label>Nome da montagem<input value={operationName} maxLength={120} disabled={Boolean(busy)}
        onChange={event => { setOperationName(event.target.value); setPreview(null) }} /></label>
      {!undoStaged && operations.length < 50 && <OperationForm key={draft === basis.document ? 'basis' : 'preview'}
        document={draft} clips={clips} path={`${path}/revisions/${basis.revision.id}/transcripts`}
        finishing={finishing} zoom={capabilities?.zoom} batch={preview ? [] : operations}
        canUndo={canUndo && !operations.length} disabled={Boolean(busy)} onAdd={step => update([...operations, step])} />}
      <SequenceColorSection path={path} revisionId={basis.revision.id} document={basis.document} capabilities={finishing} batch={operations}
        most={50 - operations.length} disabled={Boolean(busy)} onStage={steps => update([...operations, ...steps])}
        onSave={steps => operationName.trim() ? send('apply', steps) : Promise.resolve(new Error('Dê um nome à montagem antes de gravar.'))} />
      <SequenceBrollEditor path={path} items={draft.broll?.items ?? []} duration={draft.durationFrames}
        canStage={!busy && !undoStaged && operations.length < 50} onStage={step => update([...operations, step])} />
      <SequenceMusicEditor path={path} document={draft} capabilities={capabilities?.music} batch={preview ? [] : operations}
        canStage={!busy && !undoStaged && operations.length < 50} onStage={step => update([...operations, step])} />
      <SequenceGraphicsEditor items={draft.graphics?.items ?? []} duration={draft.durationFrames}
        canStage={!busy && !undoStaged && operations.length < 50} onStage={step => update([...operations, step])} />
      {capabilitiesError && <div className="assembly-actions"><p role="alert">O acabamento está indisponível. {capabilitiesError}</p>
        <button type="button" className="secondary" onClick={reload}>Tentar de novo</button></div>}
      {!!operations.length && <>
        <ol className="sequence-draft" aria-label="Operações do lote">
          {operations.map((operation, index) => <li key={index}>
            {operation.op === 'zoom' ? zoomNames[operation.preset] : labels[operation.op]}
            {voiceNote(operation)}
            {musicNote(operation)}
            {fadeNote(operation)}
            {'atFrame' in operation && ` · quadro ${operation.atFrame}`}
            {operation.op === 'put-broll' && ` · quadros ${operation.startFrame}–${operation.endFrame}`}
            {operation.op === 'put-title' && ` · «${operation.text}» · quadros ${operation.startFrame}–${operation.endFrame}`}
            {operation.op === 'put-graphics' && ` · animação ${operation.fromFrame}–${operation.toFrame} no quadro ${operation.startFrame}`}
            {operation.op === 'word-captions' && ` · até ${operation.maxWords} palavra(s) por bloco${operation.startWordIndex === undefined ? ''
              : ` · palavras ${operation.startWordIndex}–${operation.endWordIndex}`}`}
            {'word' in operation && ` · palavra ${operation.word.index}`}
            {'words' in operation && operation.words && ` · palavras ${operation.words.startWordIndex}–${operation.words.endWordIndex}`}
            {'gap' in operation && (operation.gap === 'keep' ? ' · manter lacuna' : ' · fechar lacuna')}
            {'segmentId' in operation && operation.segmentId && ` · ${(draft.segments.find(s => s.id === operation.segmentId)?.label
              ?? basis.document.segments.find(s => s.id === operation.segmentId)?.label) || operation.segmentId.slice(0, 8)}`}
            <button type="button" className="mini-button" disabled={Boolean(busy)} aria-label={`Remover operação ${index + 1}`}
              onClick={() => update(operations.filter((_, position) => position !== index))}>Remover</button>
          </li>)}
        </ol>
        <div className="assembly-actions">
          <button type="button" className="secondary" disabled={Boolean(busy) || !operationName.trim()}
            onClick={() => void send('preview')}>Simular lote</button>
          <button type="button" className="primary" disabled={Boolean(busy) || !preview}
            onClick={() => void send('apply')}>Aplicar lote</button>
        </div>
      </>}
      {busy && <p role="status">{busy === 'preview' ? 'Simulando lote…' : 'Salvando montagem…'}</p>}
      {error && <div className="assembly-actions"><p role="alert">{error}</p>
        <button type="button" className="secondary" onClick={() => void onReload()}>Atualizar histórico da montagem</button></div>}
      {preview && <>
        <p role="status">Duração de {preview.result.diff.beforeFrames} para {preview.result.diff.afterFrames} quadros.
          {' '}{preview.result.diff.segments.added.length} trecho(s) incluído(s), {preview.result.diff.segments.changed.length} alterado(s)
          e {preview.result.diff.segments.removed.length} removido(s).
          {!!preview.result.diff.tracks.changed.length && ` ${preview.result.diff.tracks.changed.length} faixa(s) alterada(s).`}</p>
        {!!preview.result.warnings?.length && <ul className="sequence-draft" aria-label="Avisos do texto">
          {preview.result.warnings.map((warning, index) => <li key={index}>{warning.message}</li>)}
        </ul>}
        {preview.result.zoomPreviews && <SequenceZoomPreview key={preview.body} path={path} body={preview.body}
          previews={preview.result.zoomPreviews} />}
        {preview.result.captionPreviews && <SequenceCaptionPreview key={preview.body} path={path} body={preview.body}
          previews={preview.result.captionPreviews.map(sample => {
            const operation = operations[sample.operationIndex]
            return { ...sample, hintedFrame: operation.op === 'layout-caption' ? previewFrames.get(operation) : undefined }
          })} />}
        {proposedBroll.length > 0 && <SequenceBrollPreview key={preview.body} path={path} body={preview.body}
          items={proposedBroll} duration={preview.result.document.durationFrames} />}
        {proposedGraphics.length > 0 && <SequenceGraphicsPreview key={`graphics-${preview.body}`} path={path} body={preview.body}
          items={proposedGraphics} duration={preview.result.document.durationFrames} />}
        {renderPlan(preview.result.document)}
      </>}
    </section>
  </>
}
