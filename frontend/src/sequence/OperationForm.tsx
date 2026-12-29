import { useState } from 'react'
import type { FormEvent } from 'react'
import type { Clip } from '../shared/projectMedia'
import { trackName } from './base/sequenceAssembly'
import type { AvKind, FinishCapabilities, Operation, SequenceDocument, ZoomCapabilities } from './base/sequenceAssembly'
import SequenceCutVersions from './SequenceCutVersions'
import { Frame, FrameRange } from './base/SequenceFrameFields'
import SequenceWordPicker from './base/SequenceWordPicker'
import SequenceFinishFields from './finish/SequenceFinishFields'
import SequenceTitleFields from './finish/SequenceTitleFields'
import { isFinishing } from './base/sequenceFinishForm'
import SequenceFadeFields from './finish/SequenceFadeFields'
import SequenceZoomFields from './framing/SequenceZoomFields'
import { CaptionFields, ManualCaptionLayout, WordCaptionFields } from './captions/SequenceCaptionFields'
import { operationNames as labels } from './operationNames'
import { readOperation } from './readOperation'

const withSegment = (op: Operation['op']) => op !== 'insert' && op !== 'add-track' && op !== 'undo' && op !== 'mix-track' &&
  op !== 'put-title' && op !== 'delete-title' && op !== 'fast-fade' && op !== 'grade-sequence'
const needsFinishing = (op: Operation['op']) => isFinishing(op) || op === 'put-title' || op === 'word-captions'

export default function OperationForm({ document, clips, path, canUndo, disabled, finishing, zoom, batch, onAdd }: {
  document: SequenceDocument; clips: Clip[]; path: string; canUndo: boolean; disabled: boolean
  finishing?: FinishCapabilities; zoom?: ZoomCapabilities; batch: Operation[]
  onAdd: (operation: Operation) => void
}) {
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
  // The panels of B-roll, graphics, music and colour have their own fields.
  const offered = (Object.keys(labels) as Operation['op'][]).filter(type => type !== 'put-broll' && type !== 'delete-broll' &&
    type !== 'put-graphics' && type !== 'delete-graphics' && type !== 'put-music' && type !== 'delete-music' && type !== 'grade-sequence' && (type !== 'undo' || canUndo))
  const canQueue = (!withSegment(op) || Boolean(selected)) && (op !== 'split' || length > 1) &&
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
      <label>Operação de montagem<select value={op} onChange={event => {
        setOp(event.target.value as Operation['op']); setUsesWords(false); setError('')
      }}>
        {offered.map(type => <option value={type} key={type}
          disabled={((withSegment(type) || type === 'fast-fade') && !document.segments.length) || (needsFinishing(type) && !finishing) || (type === 'delete-title' && !titles.length) || (type === 'zoom' && !zoom)}>
          {labels[type]}</option>)}
      </select></label>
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
