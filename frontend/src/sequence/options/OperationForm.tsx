import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import Problem from '../base/Problem'
import type { Clip } from '../../shared/projectMedia'
import { cueOfItem, isCaptionItem } from '../base/captionItems'
import { trackName } from '../base/sequenceAssembly'
import type { AvKind, FinishCapabilities, Operation, Segment, SequenceDocument, ZoomCapabilities, ZoomPreset } from '../base/sequenceAssembly'
import { RangeFields, TimeField } from '../base/SequenceTimeFields'
import { clockText, spanText } from '../base/sequenceTime'
import { useLiveForm } from '../base/useLiveForm'
import { useMarker } from '../base/usePlayhead'
import SequenceWordPicker from '../base/SequenceWordPicker'
import { isFinishing } from '../base/sequenceFinishForm'
import { changesVoice } from '../../audio/sequence/sequenceVoice'
import { CaptionFields, ManualCaptionLayout, WordCaptionFields } from '../captions/SequenceCaptionFields'
import SequenceFadeFields from '../finish/SequenceFadeFields'
import SequenceFinishFields from '../finish/SequenceFinishFields'
import SequenceTitleFields from '../finish/SequenceTitleFields'
import SequenceZoomFields from '../framing/SequenceZoomFields'
import ToolIcon from '../tools/ToolIcon'
import type { FormOpening } from '../tools/tools'
import { useDesk } from '../desk/sequenceDesk'
import { howItSaves } from './howItSaves'
import { insertAt } from './insertAt'
import { readOperation } from './readOperation'
import SequenceCutVersions from './SequenceCutVersions'

/** The operations about the whole version or about something that is not a segment. */
const withoutSegment: Operation['op'][] = ['insert', 'add-track', 'mix-track', 'put-title', 'delete-title', 'fast-fade', 'grade-sequence']
const needsFinishing = (op: Operation['op']) => isFinishing(op) || op === 'put-title' || op === 'word-captions'

/** Why this form cannot be used on what is chosen, or null. */
function refusal(op: Operation['op'], document: SequenceDocument, selected: Segment | undefined, finishing?: FinishCapabilities, zoom?: ZoomCapabilities) {
  const entry = document.assembly?.segments.find(segment => segment.input.id === selected?.id)
  if (!withoutSegment.includes(op) && !selected) return 'Não há nenhum trecho nesta montagem.'
  if ((needsFinishing(op) && !finishing) || (op === 'zoom' && !zoom)) return 'Carregando o que dá para fazer aqui…'
  if (op === 'split' && selected && selected.endFrame - selected.startFrame < 2) return 'Este trecho é curto demais para dividir.'
  if (op === 'delete-title' && !document.assembly?.titles?.length) return 'Não há título na tela para tirar. O título do trecho sai em «Título do trecho».'
  if (op === 'zoom' && entry && !entry.video) return 'A imagem deste trecho está escondida. Use «Trocar de faixa» para mostrar de novo.'
  if (op === 'mix-track' && !document.tracks.some(track => track.kind === 'audio')) return 'Esta montagem não tem faixa de som.'
  return null
}

export default function OperationForm({ opening, document, segment: selected, item, clips, path, disabled: closed, held, finishing, zoom, batch, onSegment, onAdd, onKept }: {
  opening: FormOpening
  /** The fields may still have old values, and wait (useOpening). */
  held: boolean
  document: SequenceDocument; segment?: Segment
  /** Id of the caption or of the title that is chosen on the timeline. */
  item?: string
  clips: Clip[]; path: string; disabled: boolean; finishing?: FinishCapabilities; zoom?: ZoomCapabilities; batch: Operation[]
  onSegment: (id: string) => void; onAdd: (steps: Operation[], name?: string) => void
  /** One of its changes was saved by itself, and this is the version with it. Null: the form has to start again from it. */
  onKept: (document: SequenceDocument | null) => void
}) {
  const { op } = opening
  const disabled = closed || held
  const [error, setError] = useState('')
  const [usesWords, setUsesWords] = useState(Boolean(opening.words))
  const [source, setSource] = useState<'original' | 'cut'>('original')
  const [clipId, setClipId] = useState('')
  const form = useRef<HTMLFormElement>(null)
  const { claimFocus } = useDesk()
  useEffect(() => {
    // After the anchor of the page, which would take it back when the tool came from another area.
    const timer = window.setTimeout(() => { if (claimFocus()) form.current?.focus() })
    return () => window.clearTimeout(timer)
  }, [claimFocus])
  const from = selected?.startFrame ?? 0
  const length = selected ? selected.endFrame - from : 0
  const splitting = useMarker(from + 1, from + length - 1, from + Math.floor(length / 2))
  const inserting = useMarker(0, document.durationFrames, document.durationFrames)
  const entry = document.assembly?.segments.find(segment => segment.input.id === selected?.id)
  const captionsProjected = document.tracks.find(track => track.kind === 'captions')?.items ?? []
  const cues = entry?.input.captions ?? captionsProjected.filter(cue => cue.segmentId === selected?.id).map(cue => ({
    id: cueOfItem(cue.id),
    startSeconds: (cue.start - from) / 30, endSeconds: (cue.end - from) / 30, text: cue.text ?? '',
  }))
  const cue = cues.find(candidate => item && isCaptionItem(item) && cueOfItem(item) === candidate.id)?.id
  const titles = document.assembly?.titles ?? []
  const refused = refusal(op, document, selected, finishing, zoom) ??
    ((op === 'delete-caption' || op === 'layout-caption') && !cues.length ? 'Este trecho ainda não tem legenda. Use «Legendar pela fala» ou «Escrever ou corrigir».' : null)

  const way = howItSaves(op)
  const read = (own = form.current!) => readOperation(op, selected?.id ?? '', new FormData(own), usesWords)
  const live = useLiveForm(form, {
    read, on: !refused && !held && (way === 'live' || way === 'tried'), button: way === 'tried', opens: op === 'finish-video' && opening.preset !== undefined,
    waits: step => changesVoice(step, document, batch),
    // Without any setting left, or with the zoom done, the fields are about nothing that is there.
    onKept: (step, next) => onKept(('settings' in step && step.settings === null) || way !== 'live' ? null : next),
  })
  const button = way !== 'live' || live.waiting

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (refused || disabled) return
    if (!button) { live.settle(); return }
    try {
      setError('')
      const operation = read()
      if (way === 'tried' || way === 'at once') { void live.keep(operation); return }
      if (operation.op === 'insert') onAdd(insertAt(operation, document.segments), `Inserir · em ${clockText(operation.atFrame)}`)
      else onAdd([operation])
    } catch (reason) { setError((reason as Error).message) }
  }

  return <form ref={form} className="sequence-form" tabIndex={-1} onSubmit={submit}>
    <fieldset disabled={disabled}>
      {!withoutSegment.includes(op) && selected && document.segments.length > 1 && <label>Trecho<select value={selected.id} onChange={event => onSegment(event.target.value)}>
        {document.segments.map((segment, index) => <option key={segment.id} value={segment.id}>{index + 1} · {spanText(segment.startFrame, segment.endFrame)} · {segment.label}</option>)}
      </select></label>}
      {refused ? <p role="status">{refused}</p> : <>
        <div className="assembly-fields">
          {op === 'split' && <TimeField label="Dividir em" name="atFrame" min={from + 1} max={from + length - 1} initial={splitting} from={0} />}
          {op === 'move' && <>
            <TimeField label="Levar o começo para" name="atFrame" initial={from} from={0} />
            <p>O lugar precisa estar livre. Para abrir espaço, mova ou apague o que está nele.</p>
          </>}
          {(op === 'trim' || op === 'insert') && <label>Escolher
            <select value={usesWords ? 'words' : 'frames'} onChange={event => setUsesWords(event.target.value === 'words')}>
              <option value="frames">{op === 'trim' ? 'Pelo tempo' : 'Tudo'}</option><option value="words">Pelas palavras da fala</option>
            </select>
          </label>}
          {op === 'trim' && !usesWords && <><p>Fica só o que estiver entre os dois tempos, contados do começo do trecho.</p><RangeFields length={length} start={from} /></>}
          {op === 'insert' && <>
            <label>De onde vem<select name="source" value={source} onChange={event => setSource(event.target.value === 'cut' ? 'cut' : 'original')}>
              <option value="original">Da gravação original</option><option value="cut" disabled={!clips.length}>De um corte pronto</option>
            </select></label>
            {source === 'cut' && <>
              <label>Qual corte<select value={clipId} onChange={event => setClipId(event.target.value)} required>
                <option value="">Escolha um corte</option>
                {clips.map(clip => <option key={clip.id} value={clip.id}>{clip.sequenceNumber} · {clip.title}</option>)}
              </select></label>
              {clipId && <SequenceCutVersions key={clipId} clipId={clipId} />}
            </>}
            <TimeField label="Colocar em" name="atFrame" initial={inserting} from={0} />
            <label>O que já está ali<select name="placement" defaultValue={inserting < document.durationFrames ? 'ripple' : 'gap'}>
              <option value="gap">Usar só espaço livre</option><option value="ripple">Empurrar para depois</option>
            </select></label>
            <p>Para empurrar no meio de um trecho, ele é dividido ali.</p>
          </>}
          {(op === 'trim' || op === 'insert') && usesWords && <SequenceWordPicker path={path} pin={op === 'trim' ? selected?.transcript : null} />}
          {(op === 'trim' || op === 'delete') && <label>O espaço que sobra<select name="gap">
            <option value="close">Fechar: o que vem depois encosta</option><option value="keep">Deixar vazio</option>
          </select></label>}
          {(op === 'add-track' || op === 'route' || op === 'fade') && <TrackFields operation={op} document={document} start={opening.kind} length={length} entry={entry} />}
          {op === 'captions' && <label className="assembly-check"><input type="checkbox" name="enabled" defaultChecked={entry?.captionsEnabled ?? true} /> Mostrar as legendas deste trecho</label>}
          {op === 'layout-caption' && <ManualCaptionLayout cues={cues} chosen={cue} />}
          {op === 'put-caption' && <CaptionFields cues={cues} chosen={cue} length={length} start={from} />}
          {op === 'word-captions' && finishing && <WordCaptionFields limit={finishing.wordCaptions.maxWordsPerBlock} path={path} pin={selected?.transcript} range={usesWords} onRange={setUsesWords} />}
          {op === 'delete-caption' && <label>Qual legenda<select name="cueId" required defaultValue={cue}>
            {cues.map(cue => <option key={cue.id} value={cue.id}>{cue.text}</option>)}
          </select></label>}
          {isFinishing(op) && finishing && <SequenceFinishFields operation={op} focus={opening.focus} preset={opening.preset} capabilities={finishing}
            entry={entry} document={document} segment={selected} length={length} path={path.replace(/\/transcripts$/, '')} batch={batch} />}
          {op === 'fast-fade' && <SequenceFadeFields document={document} />}
          {op === 'put-title' && finishing && <SequenceTitleFields document={document} capabilities={finishing} chosen={item} />}
          {op === 'delete-title' && <label>Qual título<select name="titleId" required defaultValue={titles.find(title => title.id === item)?.id}>
            {titles.map(title => <option key={title.id} value={title.id}>{title.text} · {spanText(title.startFrame, title.endFrame)}</option>)}
          </select></label>}
          {op === 'zoom' && selected && zoom && <SequenceZoomFields segment={selected} capabilities={zoom} start={opening.preset as ZoomPreset | undefined}
            curves={finishing?.curves ?? []} shapes={finishing?.motion.curves ?? []} path={path} usesWords={usesWords} onAnchor={setUsesWords} />}
        </div>
        {live.waiting && <p>A limpeza da voz só se escuta na prévia exata. Por isso ela espera na lista até «Aplicar».</p>}
        {button ? <button type="submit" className="primary">{op.startsWith('delete') ? 'Tirar' : 'Usar'}</button>
          : <p className="form-live"><ToolIcon name="check" /> Muda no vídeo na hora e já fica gravado. «Desfazer» volta.</p>}
      </>}
    </fieldset>
    {(error || live.problem) && <Problem>{error || live.problem}</Problem>}
  </form>
}

function TrackFields({ operation, document, start, length, entry }: {
  operation: 'add-track' | 'route' | 'fade'; document: SequenceDocument; start?: AvKind; length: number
  entry: NonNullable<SequenceDocument['assembly']>['segments'][number] | undefined
}) {
  const hasAudio = document.source.streams.some(stream => stream.kind === 'audio')
  const [kind, setKind] = useState<AvKind>(start === 'audio' && !hasAudio ? 'video' : start ?? 'video')
  const track = entry?.[kind]
  const available = document.tracks.filter(candidate => candidate.kind === kind)
  return <>
    <label>De imagem ou de som<select name="kind" value={kind} onChange={event => setKind(event.target.value === 'audio' ? 'audio' : 'video')}>
      <option value="video">Imagem</option><option value="audio" disabled={!hasAudio && operation !== 'add-track'}>Som</option>
    </select></label>
    {operation === 'add-track' && <label>Nome da faixa<input name="trackName" maxLength={60} required /></label>}
    {operation === 'route' && <label>Vai para a faixa<select key={kind} name="trackId" defaultValue={entry ? track?.trackId ?? '' : kind}>
      <option value="">{kind === 'audio' ? 'Nenhuma: o som fica mudo' : 'Nenhuma: a imagem fica escondida'}</option>
      {available.map(candidate => <option value={candidate.id} key={candidate.id}>{trackName(document, candidate.id, candidate.kind)}</option>)}
    </select></label>}
    {operation === 'fade' && <div className="assembly-pair" key={kind}>
      <TimeField label="Entra em" name="inFrames" initial={track?.fade?.inFrames ?? 0} max={length} />
      <TimeField label="Sai em" name="outFrames" initial={track?.fade?.outFrames ?? 0} max={length} />
    </div>}
  </>
}
