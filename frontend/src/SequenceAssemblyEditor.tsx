import { useId, useMemo, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { readLocation } from './navigation'
import { isRefusal, request } from './projectMedia'
import type { Clip } from './projectMedia'
import { editorClientHeader } from './editorActivity'
import type { RecordActivity } from './editorActivity'
import { readCaptionLayout, readWordCaptions, trackName, zoomNames } from './sequenceAssembly'
import type { AssemblyResult, AvKind, FinishCapabilities, Operation, SequenceDocument, SequenceRevision, WordRange,
  CaptionLayout, TranscriptPin, ZoomCapabilities, ZoomOperation, ZoomPreset } from './sequenceAssembly'
import SequenceCutVersions from './SequenceCutVersions'
import SequenceWordPicker from './SequenceWordPicker'
import SequenceFinishFields from './SequenceFinishFields'
import SequenceTitleFields from './SequenceTitleFields'
import { isFinishing, readFinishing, readTitle } from './sequenceFinishForm'
import { voiceNote } from './sequenceVoice'
import SequenceFadeFields from './SequenceFadeFields'
import { fadeNote, readFade } from './sequenceFade'
import SequenceZoomFields from './SequenceZoomFields'
import SequenceZoomPreview from './SequenceZoomPreview'
import SequenceCaptionPreview from './SequenceCaptionPreview'
import SequenceBrollEditor, { SequenceBrollPreview } from './SequenceBrollEditor'
import SequenceGraphicsEditor, { SequenceGraphicsPreview } from './SequenceGraphicsEditor'
import SequenceMusicEditor from './SequenceMusicEditor'
import { musicNote } from './sequenceMusic'
import { finishingOn, whyRefused } from './sequenceFormat'
import { useSequenceScreen } from './useSequenceScreen'
import type { CapabilitiesState } from './useSequenceScreen'
import { CaptionLayoutFields } from './SequenceCaptionReport'
import type { StageCaptionLayout } from './SequenceCaptionReport'
import type { StageReframe } from './SequenceReframeReport'
import type { StagePause } from './SequenceAudioFinishing'

const labels: Record<Operation['op'], string> = {
  split: 'Dividir trecho', trim: 'Aparar trecho', move: 'Mover trecho', insert: 'Inserir trecho',
  delete: 'Apagar trecho', 'add-track': 'Adicionar faixa', route: 'Associar ou silenciar faixa', fade: 'Ajustar fades',
  captions: 'Ativar ou ocultar legendas', 'put-caption': 'Adicionar ou editar legenda', 'delete-caption': 'Apagar legenda',
  'layout-caption': 'Ajustar quebra ou posição da legenda', undo: 'Desfazer última montagem',
  'finish-video': 'Compor e tratar imagem', 'finish-audio': 'Tratar a voz e automatizar áudio do trecho',
  'finish-text': 'Estilizar título e legendas', 'mix-track': 'Tratar a voz e mixar faixa de áudio',
  'fast-fade': 'Transparência exata ou rápida', zoom: 'Aplicar preset de zoom', 'word-captions': 'Legendar por palavra',
  'put-broll': 'Inserir ou editar B-roll', 'delete-broll': 'Remover inserção de B-roll',
  'put-graphics': 'Inserir ou editar gráfico', 'delete-graphics': 'Remover gráfico',
  'put-title': 'Inserir ou editar título com tempo próprio', 'delete-title': 'Remover título com tempo próprio',
  'put-music': 'Pôr música sob a fala', 'delete-music': 'Tirar a música',
}
const withSegment = (op: Operation['op']) => op !== 'insert' && op !== 'add-track' && op !== 'undo' && op !== 'mix-track' &&
  op !== 'put-title' && op !== 'delete-title' && op !== 'fast-fade'
const needsFinishing = (op: Operation['op']) => isFinishing(op) || op === 'put-title' || op === 'word-captions'
const value = (data: FormData, name: string) => String(data.get(name) ?? '')
const number = (data: FormData, name: string) => Number(value(data, name))
const maxFrame = Math.floor(Number.MAX_SAFE_INTEGER / 1600)

function readWords(data: FormData): WordRange {
  const transcriptRevisionId = value(data, 'transcriptRevisionId')
  if (!transcriptRevisionId) throw new Error('Escolha uma revisão de transcrição disponível.')
  return {
    transcriptRevisionId, contentHash: value(data, 'contentHash'),
    startWordIndex: number(data, 'startWordIndex'), endWordIndex: number(data, 'endWordIndex'),
  }
}

function readZoom(segmentId: string, data: FormData, usesWords: boolean): ZoomOperation {
  const command = {
    op: 'zoom' as const, segmentId, preset: value(data, 'zoomPreset') as ZoomPreset,
    factor: number(data, 'zoomFactor'), rampFrames: number(data, 'rampFrames'),
    region: { x: number(data, 'zoomX'), y: number(data, 'zoomY'), width: number(data, 'zoomWidth'), height: number(data, 'zoomHeight') },
    ...(value(data, 'returnFrame') && { returnFrame: number(data, 'returnFrame') }),
    ...(value(data, 'zoomCurve') && { curve: value(data, 'zoomCurve') }),
  }
  if (!usesWords) return { ...command, atFrame: number(data, 'atFrame') }
  const { transcriptRevisionId, contentHash, startWordIndex } = readWords(data)
  return { ...command, word: { transcriptRevisionId, contentHash, index: startWordIndex } }
}

function readOperation(op: Operation['op'], segmentId: string, data: FormData, usesWords: boolean): Operation {
  if (isFinishing(op)) return readFinishing(op, segmentId, data)
  const kind = value(data, 'kind') === 'audio' ? 'audio' : 'video'
  const gap = value(data, 'gap') === 'close' ? 'close' : 'keep'
  const atFrame = number(data, 'atFrame')
  const cueId = value(data, 'cueId')
  switch (op) {
    case 'split': return { op, segmentId, newSegmentId: crypto.randomUUID(), atFrame }
    case 'trim': return usesWords ? { op, segmentId, gap, words: readWords(data) }
      : { op, segmentId, gap, fromFrame: number(data, 'fromFrame'), toFrame: number(data, 'toFrame') }
    case 'move': return { op, segmentId, atFrame }
    case 'insert': {
      const editRevisionId = value(data, 'editRevisionId')
      if (value(data, 'source') === 'cut' && !editRevisionId) throw new Error('Selecione uma revisão de corte salva.')
      return { op, newSegmentId: crypto.randomUUID(), editRevisionId: editRevisionId || null, atFrame,
        placement: value(data, 'placement') === 'ripple' ? 'ripple' : 'gap', ...(usesWords && { words: readWords(data) }) }
    }
    case 'delete': return { op, segmentId, gap }
    case 'add-track': return { op, kind, trackId: `${kind}-${crypto.randomUUID()}`, name: value(data, 'trackName').trim() }
    case 'route': return { op, segmentId, kind, trackId: value(data, 'trackId') || null }
    case 'fade': return { op, segmentId, kind, inFrames: number(data, 'inFrames'), outFrames: number(data, 'outFrames') }
    case 'captions': return { op, segmentId, enabled: value(data, 'enabled') === 'on' }
    case 'put-caption': return { op, segmentId, cueId: cueId || crypto.randomUUID(), text: value(data, 'text'),
      ...(value(data, 'editTiming') === 'on' && { fromFrame: number(data, 'fromFrame'), toFrame: number(data, 'toFrame') }) }
    case 'layout-caption': return readCaptionLayout(data, segmentId, cueId)
    case 'delete-caption': return { op, segmentId, cueId }
    case 'word-captions': return readWordCaptions(data, segmentId, usesWords)
    case 'zoom': return readZoom(segmentId, data, usesWords)
    case 'put-title': return readTitle(data)
    case 'delete-title': return { op, id: value(data, 'titleId') }
    case 'fast-fade': return readFade(data)
    case 'undo': return { op }
    default: throw new Error('Use o painel próprio para esta operação.')
  }
}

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
  const { refused } = screen
  const finishing = useMemo(() => capabilities ? finishingOn(screen, capabilities.finishing) : undefined, [capabilities, screen])
  const latest = useRef<{ content: string; requestId: string } | null>(null)
  const draft = preview?.result.document ?? basis.document
  const undoStaged = operations.some(operation => operation.op === 'undo')
  const inserted = new Set(operations.flatMap(operation => operation.op === 'put-broll' ? [operation.id] : []))
  const proposedBroll = preview?.result.document.broll?.items.filter(item => inserted.has(item.id)) ?? []
  const placed = new Set(operations.flatMap(operation => operation.op === 'put-graphics' ? [operation.id] : []))
  const proposedGraphics = preview?.result.document.graphics?.items.filter(item => placed.has(item.id)) ?? []

  async function send(action: 'preview' | 'apply') {
    const from = readLocation()
    setBusy(action)
    setError('')
    const body = {
      contract: 'clipforge.sequence-operations', version: 1, expectedCurrentRevisionId: basis.revision.id,
      name: operationName.trim(), operations,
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
        for (const operation of operations) onActivity('command', operation.op, basis.revision.id)
        await onSaved(result.revision.id, from)
      }
    } catch (reason) {
      if (isRefusal(reason)) onActivity('refusal', `${action}-batch`, basis.revision.id)
      setError((reason as Error).message)
    }
    finally { setBusy('') }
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
      {refused.operations.has('put-broll') ? <Refused name="B-roll com fala contínua" reason={whyRefused(refused, ['put-broll'])} /> :
        <SequenceBrollEditor path={path} items={draft.broll?.items ?? []} duration={draft.durationFrames}
          canStage={!busy && !undoStaged && operations.length < 50} onStage={step => update([...operations, step])} />}
      <SequenceMusicEditor path={path} document={draft} capabilities={capabilities?.music} batch={preview ? [] : operations}
        canStage={!busy && !undoStaged && operations.length < 50} onStage={step => update([...operations, step])} />
      {refused.operations.has('put-graphics') ? <Refused name="Gráficos do motor de animação (overlay)" reason={whyRefused(refused, ['put-graphics'])} /> :
        <SequenceGraphicsEditor items={draft.graphics?.items ?? []} duration={draft.durationFrames}
          canStage={!busy && !undoStaged && operations.length < 50} onStage={step => update([...operations, step])} />}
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

/** A whole panel that this screen does not have yet. */
function Refused({ name, reason }: { name: string; reason: string }) {
  return <p className="sequence-refused"><strong>{name}</strong> · {reason}</p>
}

function OperationForm({ document, clips, path, canUndo, disabled, finishing, zoom, batch, onAdd }: {
  document: SequenceDocument; clips: Clip[]; path: string; canUndo: boolean; disabled: boolean
  finishing?: FinishCapabilities; zoom?: ZoomCapabilities; batch: Operation[]
  onAdd: (operation: Operation) => void
}) {
  const { refused } = useSequenceScreen()
  const note = useId()
  const [op, setOp] = useState<Operation['op']>(document.segments.length ? 'split' : 'insert')
  const [id, setId] = useState('')
  const [error, setError] = useState('')
  const [usesWords, setUsesWords] = useState(false)
  const [source, setSource] = useState<'original' | 'cut'>('original')
  const [clipId, setClipId] = useState('')
  const selected = document.segments.find(segment => segment.id === id) ?? document.segments[0]
  const from = selected?.startFrame ?? 0
  const length = selected ? selected.endFrame - from : 0
  const entry = document.assembly?.segments.find(segment => segment.input.id === selected?.id)
  const captionsProjected = document.tracks.find(track => track.kind === 'captions')?.items ?? []
  const cues = entry?.input.captions ?? captionsProjected.filter(cue => cue.segmentId === selected?.id).map(cue => ({
    id: cue.id.slice(cue.id.indexOf(':caption:') + ':caption:'.length),
    startSeconds: (cue.start - from) / 30, endSeconds: (cue.end - from) / 30, text: cue.text ?? '',
  }))
  const hasAudio = document.source.streams.some(stream => stream.kind === 'audio')
  const titles = document.assembly?.titles ?? []
  // The panels of B-roll, graphics and music have their own fields.
  const offered = (Object.keys(labels) as Operation['op'][]).filter(type => type !== 'put-broll' && type !== 'delete-broll' &&
    type !== 'put-graphics' && type !== 'delete-graphics' && type !== 'put-music' && type !== 'delete-music' && (type !== 'undo' || canUndo))
  const closed = offered.filter(type => refused.operations.has(type))
  const canQueue = !refused.operations.has(op) && (!withSegment(op) || Boolean(selected)) && (op !== 'split' || length > 1) &&
    ((op !== 'delete-caption' && op !== 'layout-caption') || cues.length > 0) && (op !== 'undo' || canUndo) && (!needsFinishing(op) || Boolean(finishing)) &&
    (op !== 'delete-title' || titles.length > 0) &&
    (op !== 'zoom' || Boolean(zoom && (entry ? entry.video : selected)))

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canQueue || disabled) return
    try {
      onAdd(readOperation(op, selected?.id ?? '', new FormData(event.currentTarget), usesWords))
      setError('')
    } catch (reason) { setError((reason as Error).message) }
  }

  return <form className="sequence-form" onSubmit={submit}>
    <fieldset disabled={disabled}>
      <label>Operação de montagem<select value={op} aria-describedby={closed.length ? note : undefined} onChange={event => {
        setOp(event.target.value as Operation['op']); setUsesWords(false); setError('')
      }}>
        {offered.filter(type => !closed.includes(type)).map(type => <option value={type} key={type}
          disabled={((withSegment(type) || type === 'fast-fade') && !document.segments.length) || (needsFinishing(type) && !finishing) || (type === 'delete-title' && !titles.length) || (type === 'zoom' && !zoom)}>
          {labels[type]}</option>)}
        {closed.length > 0 && <optgroup label={refused.reason} disabled>
          {closed.map(type => <option value={type} key={type}>{labels[type]}</option>)}
        </optgroup>}
      </select></label>
      {closed.length > 0 && <p id={note} className="sequence-refused">{whyRefused(refused, closed)}</p>}
      {withSegment(op) && selected && <label>Trecho para editar<select value={selected.id} onChange={event => setId(event.target.value)}>
        {document.segments.map((segment, index) => <option key={segment.id} value={segment.id}>
          {index + 1} · {segment.label} · quadros {segment.startFrame}–{segment.endFrame}
        </option>)}
      </select></label>}
      <div key={`${op}:${selected?.id}`} className="assembly-fields">
        {op === 'split' && length > 1 && <Frame label="Quadro da divisão na sequência" name="atFrame" min={from + 1}
          max={from + length - 1} initial={from + Math.floor(length / 2)} />}
        {op === 'split' && length <= 1 && <p>Escolha um trecho com ao menos dois quadros.</p>}
        {op === 'move' && <Frame label="Quadro de destino na sequência" name="atFrame" initial={from} />}
        {(op === 'trim' || op === 'insert') && <label>Selecionar pelo
          <select value={usesWords ? 'words' : 'frames'} onChange={event => setUsesWords(event.target.value === 'words')}>
            <option value="frames">{op === 'trim' ? 'Intervalo em quadros' : 'Trecho inteiro da origem'}</option>
            <option value="words">Índices de palavras</option>
          </select>
        </label>}
        {op === 'trim' && !usesWords && <FrameRange length={length} />}
        {op === 'insert' && <>
          <label>Origem da inserção<select name="source" value={source} onChange={event => setSource(event.target.value === 'cut' ? 'cut' : 'original')}>
            <option value="original">Original</option>
            <option value="cut" disabled={!clips.length}>Revisão salva de corte</option>
          </select></label>
          {source === 'cut' && <>
            <label>Corte para inserir<select value={clipId} onChange={event => setClipId(event.target.value)} required>
              <option value="">Escolher corte</option>
              {clips.map(clip => <option key={clip.id} value={clip.id}>{clip.sequenceNumber} · {clip.title}</option>)}
            </select></label>
            {clipId && <SequenceCutVersions key={clipId} clipId={clipId} />}
          </>}
          <Frame label="Quadro de inserção na sequência" name="atFrame" initial={document.durationFrames} />
          <label>Modo de inserção<select name="placement">
            <option value="gap">Ocupar espaço livre</option><option value="ripple">Deslocar os trechos seguintes</option>
          </select></label>
        </>}
        {(op === 'trim' || op === 'insert') && usesWords && <SequenceWordPicker path={path} pin={op === 'trim' ? selected?.transcript : null} />}
        {(op === 'trim' || op === 'delete') && <label>Tratamento da lacuna<select name="gap">
          <option value="keep">Manter a lacuna</option><option value="close">Fechar e deslocar os trechos seguintes</option>
        </select></label>}
        {(op === 'add-track' || op === 'route' || op === 'fade') && <TrackFields operation={op} document={document}
          hasAudio={hasAudio} length={length} entry={entry} />}
        {op === 'captions' && <label className="assembly-check"><input type="checkbox" name="enabled" defaultChecked={entry?.captionsEnabled ?? true} />
          Exibir legendas deste trecho</label>}
        {op === 'layout-caption' && <ManualCaptionLayout cues={cues} />}
        {op === 'put-caption' && <CaptionFields cues={cues} length={length} />}
        {op === 'word-captions' && finishing && <WordCaptionFields limit={finishing.wordCaptions.maxWordsPerBlock} path={path}
          pin={selected?.transcript} range={usesWords} onRange={setUsesWords} />}
        {op === 'delete-caption' && <label>Legenda para apagar<select name="cueId" required>
          {cues.map(cue => <option key={cue.id} value={cue.id}>{cue.text}</option>)}
        </select></label>}
        {isFinishing(op) && finishing && <SequenceFinishFields operation={op} capabilities={finishing}
          entry={entry} document={document} segment={selected} length={length}
          path={path.replace(/\/transcripts$/, '')} batch={batch} />}
        {op === 'fast-fade' && <SequenceFadeFields document={document} />}
        {op === 'put-title' && finishing && <SequenceTitleFields document={document} capabilities={finishing} />}
        {op === 'delete-title' && <label>Título para remover<select name="titleId" required>
          {titles.map(title => <option key={title.id} value={title.id}>{title.text} · quadros {title.startFrame}–{title.endFrame}</option>)}
        </select></label>}
        {op === 'zoom' && selected && zoom && (entry && !entry.video ? <p>Associe o trecho a uma faixa de vídeo para aplicar o zoom.</p> :
          <SequenceZoomFields segment={selected} capabilities={zoom} curves={finishing?.curves ?? []} shapes={finishing?.motion.curves ?? []} path={path} usesWords={usesWords} onAnchor={setUsesWords} />)}
      </div>
      <button type="submit" className="secondary" disabled={!canQueue}>Adicionar ao lote</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </form>
}

function Frame({ label, name, initial, min = 0, max = maxFrame }: {
  label: string; name: string; initial: number; min?: number; max?: number
}) {
  return <label>{label}<input type="number" name={name} min={min} max={max} step={1} defaultValue={initial} required /></label>
}

function FrameRange({ length, from = 0, to = length }: { length: number; from?: number; to?: number }) {
  return <div className="assembly-pair">
    <Frame label="Quadro inicial no trecho" name="fromFrame" initial={from} max={Math.max(0, length - 1)} />
    <Frame label="Quadro final exclusivo no trecho" name="toFrame" initial={to} min={1} max={length} />
  </div>
}

function TrackFields({ operation, document, hasAudio, length, entry }: {
  operation: 'add-track' | 'route' | 'fade'; document: SequenceDocument; hasAudio: boolean; length: number
  entry: NonNullable<SequenceDocument['assembly']>['segments'][number] | undefined
}) {
  const [kind, setKind] = useState<AvKind>('video')
  const track = entry?.[kind]
  const available = document.tracks.filter(candidate => candidate.kind === kind)
  return <>
    <label>Tipo de faixa<select name="kind" value={kind} onChange={event => setKind(event.target.value === 'audio' ? 'audio' : 'video')}>
      <option value="video">Vídeo</option><option value="audio" disabled={!hasAudio && operation !== 'add-track'}>Áudio</option>
    </select></label>
    {operation === 'add-track' && <label>Nome da faixa<input name="trackName" maxLength={60} required /></label>}
    {operation === 'route' && <label>Faixa de destino<select key={kind} name="trackId" defaultValue={entry ? track?.trackId ?? '' : kind}>
      <option value="">Sem faixa</option>
      {available.map(candidate => <option value={candidate.id} key={candidate.id}>{trackName(document, candidate.id, candidate.kind)}</option>)}
    </select></label>}
    {operation === 'fade' && <div className="assembly-pair" key={kind}>
      <Frame label="Fade de entrada em quadros" name="inFrames" initial={track?.fade?.inFrames ?? 0} max={length} />
      <Frame label="Fade de saída em quadros" name="outFrames" initial={track?.fade?.outFrames ?? 0} max={length} />
    </div>}
  </>
}

function WordCaptionFields({ limit, path, pin, range, onRange }: {
  limit: number; path: string; pin?: TranscriptPin | null; range: boolean; onRange: (range: boolean) => void
}) {
  const { format } = useSequenceScreen()
  const [placed, setPlaced] = useState(false)
  return <>
    <p>As legendas deste intervalo são refeitas com o tempo de cada palavra da transcrição. O texto que você já corrigiu continua.</p>
    <label>Máximo de palavras por bloco<input type="number" name="maxWords" min={1} max={limit} step={1} required /></label>
    <label>Palavras para legendar<select value={range ? 'range' : 'all'} onChange={event => onRange(event.target.value === 'range')}>
      <option value="all">Todas as do trecho</option><option value="range">Um intervalo de palavras</option>
    </select></label>
    <SequenceWordPicker path={path} pin={pin} range={range} />
    <label className="assembly-check"><input type="checkbox" name="wordPlacement" checked={placed}
      onChange={event => setPlaced(event.target.checked)} /> Escolher a posição destas legendas</label>
    {placed && <div className="assembly-pair">
      <label>Posição horizontal (px)<input type="number" name="wordX" min={0} max={format.width} step="any" required /></label>
      <label>Posição vertical (px)<input type="number" name="wordY" min={0} max={format.height} step="any" required /></label>
    </div>}
  </>
}

function ManualCaptionLayout({ cues }: { cues: NonNullable<SequenceDocument['assembly']>['segments'][number]['input']['captions'] }) {
  const [id, setId] = useState('')
  const cue = cues.find(item => item.id === id) ?? cues[0]
  if (!cue) return <p>Este trecho ainda não tem legendas.</p>
  return <>
    <label>Legenda para ajustar<select name="cueId" value={cue.id} onChange={event => setId(event.target.value)}>
      {cues.map(item => <option key={item.id} value={item.id}>{item.text}</option>)}
    </select></label>
    <CaptionLayoutFields key={cue.id} text={cue.text} position={cue.position} allowClear />
  </>
}

function CaptionFields({ cues, length }: {
  cues: NonNullable<SequenceDocument['assembly']>['segments'][number]['input']['captions']; length: number
}) {
  const [id, setId] = useState('')
  const [timing, setTiming] = useState(false)
  const selected = cues.find(cue => cue.id === id)
  return <>
    <label>Legenda para editar<select name="cueId" value={id} onChange={event => { setId(event.target.value); setTiming(false) }}>
      <option value="">Nova legenda</option>{cues.map(cue => <option key={cue.id} value={cue.id}>{cue.text}</option>)}
    </select></label>
    <label>Texto da legenda<textarea key={id} name="text" maxLength={500} defaultValue={selected?.text ?? ''} required /></label>
    {selected ? <label className="assembly-check"><input type="checkbox" name="editTiming" checked={timing}
      onChange={event => setTiming(event.target.checked)} /> Alterar intervalo da legenda</label>
      : <input type="hidden" name="editTiming" value="on" />}
    {(!selected || timing) && <FrameRange key={id} length={length}
      from={selected ? Math.floor(selected.startSeconds * 30 + 1e-9) : 0}
      to={selected ? Math.ceil(selected.endSeconds * 30 - 1e-9) : length} />}
  </>
}
