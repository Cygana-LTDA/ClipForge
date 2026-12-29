import { useState } from 'react'
import { trackName } from '../base/sequenceAssembly'
import NumberField from '../base/NumberField'
import SequenceHighlightFields from '../captions/SequenceHighlightFields'
import { SegmentVoiceFields, TrackVoiceFields } from '../../audio/sequence/SequenceVoiceFields'
import { currentMix, soundTrackOf, voiceChoice } from '../../audio/sequence/sequenceVoice'
import { currentFinish } from '../base/sequenceFinishForm'
import type { CurrentFinish, FinishOperation } from '../base/sequenceFinishForm'
import { videoClock } from '../../color/sequenceColor'
import type { AssemblyEntry, FinishCapabilities, FinishKeys, Operation, Segment, SequenceDocument, TextFinish, TrackMix, VideoFinish } from '../base/sequenceAssembly'
import type { FormFocus } from '../tools/tools'
import { namedOptions } from './finishNames'
import Keyframes from './Keyframes'
import Typography from './Typography'
import VideoFields from './VideoFields'

const clearing: Record<FinishOperation['op'], string> = {
  'finish-video': 'Tirar todos os ajustes de imagem deste trecho', 'finish-audio': 'Tirar todos os ajustes de som deste trecho: volume, lado e voz',
  'mix-track': 'Tirar todos os ajustes desta faixa: volume, lado, silêncio e voz', 'finish-text': 'Tirar o título e o estilo da legenda deste trecho',
}

export default function SequenceFinishFields({ operation, focus, preset, capabilities, entry, document, segment, length, path, batch }: {
  operation: FinishOperation['op']; focus?: FormFocus; preset?: string; capabilities: FinishCapabilities; entry?: AssemblyEntry; document: SequenceDocument
  segment?: Segment; length: number
  /** Address of the saved version. */
  path: string
  /** Changes that already wait and that `document` does not show yet. */
  batch: Operation[]
}) {
  const [clear, setClear] = useState(false)
  const audioTracks = document.tracks.filter(track => track.kind === 'audio')
  const [trackId, setTrackId] = useState(soundTrackOf(document, segment?.id) ?? audioTracks[0]?.id ?? '')
  const image = currentFinish('finish-video', document, segment?.id, batch)
  const text = currentFinish('finish-text', document, segment?.id, batch)
  const timed: CurrentFinish<VideoFinish | TextFinish> | undefined = operation === 'finish-video' ? image : text
  const inheritedKeys = timed?.settings.keys
  const keys = timed?.offset ? {} : Object.fromEntries(Object.entries(inheritedKeys ?? {})
    .map(([name, points]) => [name, points.filter(point => point.frame < length)]).filter(([, points]) => points.length > 0))
  const changedClock = Boolean(inheritedKeys && (timed?.offset ||
    Object.values(inheritedKeys).some(points => points.some(point => point.frame >= length))))
  const clock = videoClock(image, length)

  return <>
    {operation === 'mix-track' && <label>Qual faixa<select name="mixTrack" value={trackId} required onChange={event => setTrackId(event.target.value)}>
      {audioTracks.map(track => <option key={track.id} value={track.id}>{trackName(document, track.id, 'audio')}</option>)}
    </select></label>}
    {!clear && <div className="assembly-fields">
      {changedClock && operation === 'finish-text' && <p>O trecho foi aparado. Usar estes ajustes troca o movimento que o título tinha, e os pontos novos começam no trecho de agora.</p>}
      {operation === 'finish-video' && segment && <VideoFields focus={focus} preset={preset} segment={segment} projectId={document.source.projectId} capabilities={capabilities} initial={image?.settings}
        length={length} offset={image?.offset ?? 0} keyExtent={clock.extent} colourMoves={clock.colourMoves} />}
      {operation === 'finish-audio' && <SoundFields document={document} segment={segment} length={length} batch={batch} capabilities={capabilities} />}
      {operation === 'mix-track' && <MixFields key={trackId} document={document} trackId={trackId} batch={batch} capabilities={capabilities} />}
      {operation === 'finish-text' && <TextFields focus={focus} entry={entry} text={text?.settings} capabilities={capabilities} initialKeys={keys} length={length}
        background={segment && `${path}/segments/${segment.id}/caption-background`} />}
    </div>}
    <label className="assembly-check"><input name="clearFinish" type="checkbox" checked={clear} onChange={event => setClear(event.target.checked)} /> {clearing[operation]}</label>
  </>
}

/** Volume, balance and voice go in the same operation, which replaces the whole group: the form always shows and sends the three. */
function SoundFields({ document, segment, length, batch, capabilities }: {
  document: SequenceDocument; segment?: Segment; length: number; batch: Operation[]; capabilities: FinishCapabilities
}) {
  const sound = currentFinish('finish-audio', document, segment?.id, batch)
  const trackId = soundTrackOf(document, segment?.id)
  const keys = sound?.settings.keys ?? {}
  const offset = sound?.offset ?? 0
  const extent = Math.max(length + offset, ...Object.values(keys).flatMap(points => points.map(point => point.frame + 1)))
  // A trimmed or stretched segment keeps the clock of its keys: starting it again would lose the volume of who only changed the voice.
  const preserveClock = Object.keys(keys).length > 0 && (offset !== 0 || extent > length)
  return <>
    <SegmentVoiceFields own={sound?.settings.voice} track={currentMix(document, trackId, batch)?.voice}
      trackLabel={trackId && trackName(document, trackId, 'audio')} capabilities={capabilities.voice} />
    {preserveClock && <>
      <input type="hidden" name="preserveClock" value="true" />
      {offset >= 0 && <p>O trecho foi aparado. O volume e o lado do som continuam como estavam: os pontos de antes do começo aparecem com tempo negativo.</p>}
    </>}
    <Keyframes parameters={capabilities.audio} initial={keys} capabilities={capabilities} length={preserveClock ? extent : length} offset={preserveClock ? offset : 0} open />
  </>
}

function MixFields({ document, trackId, batch, capabilities }: {
  document: SequenceDocument; trackId: string; batch: Operation[]; capabilities: FinishCapabilities
}) {
  const initial: TrackMix | undefined = currentMix(document, trackId, batch)
  const choices = document.segments.filter(segment => soundTrackOf(document, segment.id) === trackId)
    .map(segment => voiceChoice(currentFinish('finish-audio', document, segment.id, batch)?.settings.voice))
  const [preset, setPreset] = useState('')
  const mix = capabilities.mixPresets[preset] ?? initial
  return <>
    <label>Começar de<select value={preset} onChange={event => setPreset(event.target.value)}>
      <option value="">Como está agora</option>{namedOptions(Object.keys(capabilities.mixPresets))}
    </select></label>
    <div key={preset} className="assembly-pair">
      <NumberField label="Volume (dB; 0 é como foi gravado)" name="trackGain" initial={mix?.gain ?? 0} min={-60} max={12} />
      <NumberField label="Lado (−1 é a esquerda, 1 é a direita)" name="trackPan" initial={mix?.pan ?? 0} min={-1} max={1} />
      <label className="assembly-check"><input name="trackMuted" type="checkbox" defaultChecked={mix?.muted ?? false} /> Deixar esta faixa muda</label>
    </div>
    {/* Outside the ready choice: a volume never touches the voice. */}
    <TrackVoiceFields initial={initial?.voice} own={choices.filter(choice => choice === 'own').length}
      off={choices.filter(choice => choice === 'off').length} capabilities={capabilities.voice} />
  </>
}

function TextFields({ focus, entry, text, capabilities, initialKeys, length, background }: {
  focus?: FormFocus; entry?: AssemblyEntry; text?: TextFinish; capabilities: FinishCapabilities; initialKeys: FinishKeys; length: number; background?: string
}) {
  const [title, setTitle] = useState(text?.title ?? '')
  const [captions, setCaptions] = useState(Boolean(text?.captionStyle) || focus === 'caption-style')
  const [highlight, setHighlight] = useState(Boolean(text?.highlight) || focus === 'highlight')
  const words = entry?.input.captions.filter(cue => cue.words) ?? []
  return <>
    <details className="finish-details" open={focus === 'title' || !focus}><summary>Título do trecho</summary>
      <label>Texto<textarea name="title" value={title} maxLength={200} onChange={event => setTitle(event.target.value)} /></label>
      {title.trim() && <>
        <Typography prefix="title" label="Letra do título" capabilities={capabilities} initial={text?.titleStyle ?? capabilities.textPresets['safe-title']} />
        <Keyframes parameters={capabilities.title} initial={initialKeys} capabilities={capabilities} length={length} shapes={capabilities.motion.curves}
          single={length > capabilities.maxAnimatedTitle} />
      </>}
    </details>
    <details className="finish-details" open={focus === 'caption-style' || focus === 'highlight'}><summary>Letra da legenda</summary>
      <label className="assembly-check"><input type="checkbox" name="customCaptions" checked={captions} onChange={event => setCaptions(event.target.checked)} /> Escolher a letra das legendas deste trecho</label>
      {captions && <Typography prefix="caption" label="Letra das legendas" capabilities={capabilities} initial={text?.captionStyle ?? capabilities.textPresets['clean-caption']} />}
    </details>
    <details className="finish-details" open={focus === 'highlight'}><summary>Destacar a palavra falada</summary>
      <label className="assembly-check"><input type="checkbox" name="highlight" checked={highlight} onChange={event => setHighlight(event.target.checked)} /> Destacar a palavra que está sendo falada</label>
      {highlight && <>
        {!words.length && <p>O destaque só aparece em legendas com o tempo de cada palavra. Use «Legendar pela fala» neste trecho.</p>}
        <SequenceHighlightFields initial={text?.highlight} capabilities={capabilities.wordCaptions} resting={capabilities.textPresets['clean-caption']} styled={captions} background={background}
          cues={words.map(cue => cue.text)} />
      </>}
    </details>
  </>
}
