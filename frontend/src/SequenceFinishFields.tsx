import { useState } from 'react'
import { trackName } from './sequenceAssembly'
import SequenceCurveField from './SequenceCurveField'
import { curveNames } from './sequenceCurves'
import SequenceFramingFields from './SequenceFramingFields'
import SequenceHighlightFields from './SequenceHighlightFields'
import { SegmentVoiceFields, TrackVoiceFields } from './SequenceVoiceFields'
import { currentMix, soundTrackOf, voiceChoice } from './sequenceVoice'
import { currentFinish } from './sequenceFinishForm'
import type { CurrentFinish, FinishOperation } from './sequenceFinishForm'
import { oldColors } from './sequenceColor'
import { useSequenceScreen } from './useSequenceScreen'
import type { AssemblyEntry, FinishCapabilities, FinishKeys, FinishParameter, FinishType,
  Operation, Segment, SequenceDocument, TextFinish, TrackMix, VideoFinish } from './sequenceAssembly'

const names: Record<string, string> = {
  x: 'Posição X', y: 'Posição Y', scaleX: 'Escala X', scaleY: 'Escala Y', anchorX: 'Âncora X', anchorY: 'Âncora Y',
  rotation: 'Rotação', opacity: 'Opacidade', brightness: 'Brilho', contrast: 'Contraste', saturation: 'Saturação',
  gain: 'Ganho', pan: 'Balanço', ...curveNames,
  dissolve: 'Dissolução', 'slide-left': 'Deslizar à esquerda', 'slide-right': 'Deslizar à direita',
  'dip-black': 'Passar pelo preto', 'dip-white': 'Passar pelo branco',
  sans: 'Sem serifa', serif: 'Serifada', mono: 'Monoespaçada', 'blurred-fit': 'Encaixar com fundo desfocado',
  'full-screen': 'Preencher quadro', 'picture-in-picture': 'Janela sobreposta',
  dialogue: 'Diálogo', background: 'Fundo a −18 dB',
}
const unitNames: Record<string, string> = { factor: 'fator', deg: '°', offset: 'offset', balance: '−1 a +1' }
const options = (values: string[]) => values.map(value => <option key={value} value={value}>{names[value] ?? value}</option>)

export default function SequenceFinishFields({ operation, capabilities, entry, document, segment, length, path, batch }: {
  operation: FinishOperation['op']; capabilities: FinishCapabilities; entry?: AssemblyEntry; document: SequenceDocument
  segment?: Segment; length: number
  /** Address of the saved version. */
  path: string
  /** Operations already in the batch that `document` does not show yet. */
  batch: Operation[]
}) {
  const [clear, setClear] = useState(false)
  const audioTracks = document.tracks.filter(track => track.kind === 'audio')
  const [trackId, setTrackId] = useState(audioTracks[0]?.id ?? '')
  const image = currentFinish('finish-video', document, segment?.id, batch)
  const text = currentFinish('finish-text', document, segment?.id, batch)
  const timed: CurrentFinish<VideoFinish | TextFinish> | undefined = operation === 'finish-video' ? image : text
  const inheritedKeys = timed?.settings.keys
  const keys = timed?.offset ? {} : Object.fromEntries(Object.entries(inheritedKeys ?? {})
    .map(([name, points]) => [name, points.filter(point => point.frame < length)]).filter(([, points]) => points.length > 0))
  const changedClock = Boolean(inheritedKeys && (timed?.offset ||
    Object.values(inheritedKeys).some(points => points.some(point => point.frame >= length))))
  const videoKeyExtent = Math.max(length + (image?.offset ?? 0),
    ...Object.values(image?.settings.keys ?? {}).flatMap(points => points.map(point => point.frame + 1)),
    ...(image?.settings.framing?.points ?? []).map(point => point.frame + 1),
    ...(image?.settings.grade?.layers ?? []).flatMap(layer => Object.values(layer.keys ?? {}).flatMap(points => points.map(point => point.frame + 1))))

  return <>
    {operation === 'mix-track' && <label>Faixa para mixar<select name="mixTrack" value={trackId} required
      onChange={event => setTrackId(event.target.value)}>
      {audioTracks.map(track => <option key={track.id} value={track.id}>{trackName(document, track.id, 'audio')}</option>)}
    </select></label>}
    <label className="assembly-check"><input name="clearFinish" type="checkbox" checked={clear}
      onChange={event => setClear(event.target.checked)} /> {operation === 'finish-audio' ? 'Remover todos os ajustes de som deste trecho: volume, balanço e voz'
        : operation === 'mix-track' ? 'Remover todos os ajustes desta faixa: volume, balanço, silêncio e voz' : 'Remover ajustes desta operação'}</label>
    {!clear && <div className="assembly-fields">
      {changedClock && operation === 'finish-text' && <p>O trecho foi aparado. Gravar esta operação substitui a animação anterior.
        Os novos quadros-chave começam no trecho atual.</p>}
      {operation === 'finish-video' && segment && <VideoFields segment={segment} projectId={document.source.projectId} capabilities={capabilities} initial={image?.settings}
        length={length} offset={image?.offset ?? 0} keyExtent={videoKeyExtent} />}
      {operation === 'finish-audio' && <SoundFields document={document} segment={segment} length={length} batch={batch} capabilities={capabilities} />}
      {operation === 'mix-track' && <MixFields key={trackId} document={document} trackId={trackId} batch={batch} capabilities={capabilities} />}
      {operation === 'finish-text' && <TextFields entry={entry} text={text?.settings} capabilities={capabilities} initialKeys={keys} length={length}
        background={segment && `${path}/segments/${segment.id}/caption-background`} />}
    </div>}
  </>
}

function VideoFields({ segment, projectId, capabilities, initial, length, offset, keyExtent }: {
  segment: Segment; projectId: string; capabilities: FinishCapabilities; initial?: VideoFinish; length: number; offset: number; keyExtent: number
}) {
  const [preset, setPreset] = useState('')
  const grade = initial?.grade
  // A preset is about the framing: the colour of the segment stays, on the clock where its keys are.
  const current = capabilities.videoPresets[preset] ? { ...capabilities.videoPresets[preset], ...(grade && { grade }) } : initial
  const preserveClock = (!preset || Boolean(grade?.layers.some(layer => layer.keys))) && (offset > 0 || keyExtent > length)
  return <>
    <label>Preset de imagem<select value={preset} onChange={event => setPreset(event.target.value)}>
      <option value="">Ajuste manual</option>{options(Object.keys(capabilities.videoPresets))}
    </select></label>
    {preserveClock && <>
      <input type="hidden" name="preserveClock" value="true" />
      <p>O trecho começa no quadro {offset} do relógio da animação. As chaves fora do trecho conservam a interpolação das bordas.</p>
    </>}
    <VideoParameters key={preset} segment={segment} projectId={projectId} offset={preserveClock ? offset : 0} settings={current} keys={current?.keys ?? {}}
      capabilities={capabilities} length={length} keyExtent={preserveClock ? keyExtent : length} preserveClock={preserveClock} />
  </>
}

const liveNames = (live: NonNullable<VideoFinish['live']>) => [
  Object.values(live).some(item => item.repeat) && 'a repetição', Object.values(live).some(item => item.wobble) && 'o tremor',
].filter(Boolean).join(' e ')

function VideoParameters({ segment, projectId, offset, settings, keys, capabilities, length, keyExtent, preserveClock }: {
  segment: Segment; projectId: string; offset: number
  settings?: VideoFinish; keys: FinishKeys; capabilities: FinishCapabilities; length: number; keyExtent: number; preserveClock: boolean
}) {
  const [transition, setTransition] = useState(settings?.transition?.kind ?? '')
  const [moving, setMoving] = useState(Boolean(settings?.framing))
  // The horizontal has no fit or background of its own to start from: left out, the API takes the choice of the sequence, or asks.
  const { limits } = useSequenceScreen()
  const inherited = limits && <option value="">O da sequência</option>
  // The API takes the colour of the segment or the three old controls, never both.
  const isOld = (name: string) => (oldColors as readonly string[]).includes(name)
  const withoutOld = <T,>(group: Record<string, T>) => (settings?.grade ? Object.fromEntries(Object.entries(group).filter(([name]) => !isOld(name))) : group)
  return <>
    <div className="assembly-pair">
      <label>Encaixe<select name="fit" defaultValue={settings?.fit ?? (limits ? '' : 'fit')}>
        {inherited}<option value="fit">Encaixar</option><option value="fill">Preencher</option>
      </select></label>
      <label>Fundo<select name="background" defaultValue={settings?.background ?? (limits ? '' : 'blur')}>
        {inherited}<option value="blur">Desfocado</option><option value="black">Preto</option><option value="transparent">Transparente</option>
      </select></label>
    </div>
    <NumberField label="Desfoque da imagem (px)" name="blur" initial={settings?.blur ?? 0} min={0} max={16} />
    <details className="finish-details" open={moving}><summary>Recorte da fonte</summary>
      <label>Tipo de recorte<select value={moving ? 'framing' : 'edges'} onChange={event => setMoving(event.target.value === 'framing')}>
        <option value="edges">Fixo, por bordas</option><option value="framing">Enquadramento que se move na fonte</option>
      </select></label>
      {moving ? <SequenceFramingFields initial={settings?.framing} capabilities={capabilities.framing} segment={segment} projectId={projectId}
        offset={offset} length={length} extent={keyExtent} curves={capabilities.curves} shapes={capabilities.motion.curves} />
        : <div className="assembly-pair">{([['left', 'Esquerda'], ['top', 'Topo'], ['right', 'Direita'], ['bottom', 'Base']] as const)
        .map(([name, label]) => <NumberField key={name} label={`${label} (fração)`} name={name}
          initial={settings?.crop?.[name] ?? 0} min={0} max={.9} />)}</div>}
    </details>
    <label>Transição de entrada<select name="transition" value={transition} disabled={length < 2}
      onChange={event => setTransition(event.target.value)}>
      <option value="">Corte direto</option>{options(capabilities.transitions)}
    </select></label>
    {transition && length >= 2 && <div className="assembly-pair">
      <NumberField label="Duração da transição (quadros)" name="transitionFrames" min={2}
        max={Math.min(length, capabilities.maxTransition)} initial={settings?.transition?.frames ?? Math.min(length, 12)} step={1} />
      <label>Curva da transição<select name="transitionCurve" defaultValue={settings?.transition?.curve ?? 'ease-in-out'}>
        {options(capabilities.curves)}
      </select></label>
    </div>}
    {settings?.live && <label className="assembly-check"><input name="live" type="checkbox" value={JSON.stringify(settings.live)} defaultChecked />
      {' '}Manter {liveNames(settings.live)}</label>}
    {settings?.grade && <>
      <input type="hidden" name="grade" value={JSON.stringify(settings.grade)} />
      <p>A cor deste trecho está no painel Cor e fica como está. Brilho, contraste e saturação antigos não andam junto com ela.</p>
    </>}
    <Keyframes parameters={withoutOld(capabilities.video)} initial={withoutOld(keys)} capabilities={capabilities} length={keyExtent} shapes={capabilities.motion.curves}
      frameLabel={preserveClock ? 'Quadro no relógio da animação' : undefined} />
  </>
}

/** Volume, balance and voice go in the same operation, which replaces the whole group: the form always shows and sends the three. */
function SoundFields({ document, segment, length, batch, capabilities }: {
  document: SequenceDocument; segment?: Segment; length: number; batch: Operation[]; capabilities: FinishCapabilities
}) {
  const sound = currentFinish('finish-audio', document, segment?.id, batch)
  const trackId = soundTrackOf(document, segment?.id)
  const keys = sound?.settings.keys ?? {}
  const extent = Math.max(length + (sound?.offset ?? 0), ...Object.values(keys).flatMap(points => points.map(point => point.frame + 1)))
  // A trimmed segment keeps the clock of its keys: starting it again would lose the volume of who only changed the voice.
  const preserveClock = Object.keys(keys).length > 0 && extent > length
  return <>
    <SegmentVoiceFields own={sound?.settings.voice} track={currentMix(document, trackId, batch)?.voice}
      trackLabel={trackId && trackName(document, trackId, 'audio')} capabilities={capabilities.voice} />
    {preserveClock && <>
      <input type="hidden" name="preserveClock" value="true" />
      <p>O trecho foi aparado e começa no quadro {sound?.offset ?? 0} do relógio da animação. O volume e o balanço continuam como estavam.</p>
    </>}
    <Keyframes parameters={capabilities.audio} initial={keys} capabilities={capabilities} length={preserveClock ? extent : length}
      frameLabel={preserveClock ? 'Quadro no relógio da animação' : undefined} />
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
    <label>Preset de áudio<select value={preset} onChange={event => setPreset(event.target.value)}>
      <option value="">Ajuste manual</option>{options(Object.keys(capabilities.mixPresets))}
    </select></label>
    <div key={preset} className="assembly-pair">
      <NumberField label="Ganho da faixa (dB)" name="trackGain" initial={mix?.gain ?? 0} min={-60} max={12} />
      <NumberField label="Balanço da faixa" name="trackPan" initial={mix?.pan ?? 0} min={-1} max={1} />
      <label className="assembly-check"><input name="trackMuted" type="checkbox" defaultChecked={mix?.muted ?? false} /> Silenciar faixa</label>
    </div>
    {/* Outside the preset: choosing a volume preset never touches the voice. */}
    <TrackVoiceFields initial={initial?.voice} own={choices.filter(choice => choice === 'own').length}
      off={choices.filter(choice => choice === 'off').length} capabilities={capabilities.voice} />
  </>
}

function TextFields({ entry, text, capabilities, initialKeys, length, background }: {
  entry?: AssemblyEntry; text?: TextFinish; capabilities: FinishCapabilities; initialKeys: FinishKeys; length: number; background?: string
}) {
  const [title, setTitle] = useState(text?.title ?? '')
  const [captions, setCaptions] = useState(Boolean(text?.captionStyle))
  const [highlight, setHighlight] = useState(Boolean(text?.highlight))
  return <>
    <label>Título do trecho<textarea name="title" value={title} maxLength={200} onChange={event => setTitle(event.target.value)} /></label>
    {title.trim() && <>
      <Typography prefix="title" label="Tipografia do título" capabilities={capabilities}
        initial={text?.titleStyle ?? capabilities.textPresets['safe-title']} />
      <Keyframes parameters={capabilities.title} initial={initialKeys} capabilities={capabilities} length={length} shapes={capabilities.motion.curves}
        single={length > capabilities.maxAnimatedTitle} />
    </>}
    <label className="assembly-check"><input type="checkbox" name="customCaptions" checked={captions}
      onChange={event => setCaptions(event.target.checked)} /> Personalizar tipografia das legendas</label>
    {captions && <Typography prefix="caption" label="Tipografia das legendas" capabilities={capabilities}
      initial={text?.captionStyle ?? capabilities.textPresets['clean-caption']} />}
    <label className="assembly-check"><input type="checkbox" name="highlight" checked={highlight}
      onChange={event => setHighlight(event.target.checked)} /> Destacar a palavra que está sendo falada</label>
    {highlight && <>
      {!entry?.input.captions.some(cue => cue.words) && <p>O destaque só aparece em legendas com o tempo de cada palavra. Use «Legendar por palavra» neste trecho.</p>}
      <SequenceHighlightFields initial={text?.highlight} capabilities={capabilities.wordCaptions} resting={capabilities.textPresets['clean-caption']} styled={captions} background={background}
        cues={entry?.input.captions.filter(cue => cue.words).map(cue => cue.text) ?? []} />
    </>}
  </>
}

export function Typography({ prefix, label, capabilities, initial }: { prefix: string; label: string; capabilities: FinishCapabilities; initial: FinishType }) {
  const { fonts, heavyFonts } = capabilities
  const { format } = useSequenceScreen()
  const [font, setFont] = useState(initial.font)
  return <details className="finish-details" open>
    <summary>{label}</summary>
    <div className="assembly-pair">
      <label>Fonte<select name={prefix + 'Font'} value={font} onChange={event => setFont(event.target.value)}>
        {options(fonts.includes(initial.font) ? fonts : [...fonts, initial.font])}
      </select></label>
      <label>Alinhamento<select name={prefix + 'Align'} defaultValue={initial.align}>
        <option value="left">Esquerda</option><option value="center">Centro</option><option value="right">Direita</option>
      </select></label>
      <NumberField label="Tamanho (px)" name={prefix + 'Size'} initial={initial.size} min={24} max={140} step={1} />
      <label>Cor<input name={prefix + 'Color'} type="color" defaultValue={initial.color} /></label>
      <NumberField label="Contorno (px)" name={prefix + 'Outline'} initial={initial.outline} min={0} max={12} />
      <NumberField label="Sombra (px)" name={prefix + 'Shadow'} initial={initial.shadow} min={0} max={12} />
      <NumberField label="Espaçamento (px)" name={prefix + 'Tracking'} initial={initial.tracking} min={-4} max={16} />
      <NumberField label="Posição horizontal (px)" name={prefix + 'X'} initial={initial.x} min={0} max={format.width} />
      <NumberField label="Posição vertical (px)" name={prefix + 'Y'} initial={initial.y} min={0} max={format.height} />
      <label className="assembly-check"><input name={prefix + 'Bold'} type="checkbox" defaultChecked={initial.bold} /> Negrito</label>
      {(heavyFonts.includes(font) || initial.weight) && <label className="assembly-check"><input name={prefix + 'Heavy'} type="checkbox"
        defaultChecked={initial.weight === 'heavy'} /> Peso acima do negrito</label>}
      <label className="assembly-check"><input name={prefix + 'Box'} type="checkbox" defaultChecked={initial.box} /> Fundo do texto</label>
    </div>
  </details>
}

const written = (value: number) => String(value).replace('.', ',')

export function Keyframes({ parameters, initial, capabilities, length, shapes, single = false, frameLabel = 'Quadro no trecho' }: {
  parameters: Record<string, FinishParameter>; initial: FinishKeys; capabilities: FinishCapabilities; length: number; single?: boolean
  /** Curves with numbers, where the parameters take them. */
  shapes?: string[]; frameLabel?: string
}) {
  const [keys, setKeys] = useState<FinishKeys>(initial)
  const [parameter, setParameter] = useState(Object.keys(parameters)[0])
  const max = single ? 1 : Math.min(capabilities.maxKeys, length)
  function add() {
    const points = keys[parameter] ?? []
    let frame = points.at(-1)?.frame ?? -1
    frame = frame + 1 < length ? frame + 1 : 0
    while (points.some(point => point.frame === frame)) frame += 1
    setKeys({ ...keys, [parameter]: [...points, { frame, value: parameters[parameter].default, curve: 'linear' }] })
  }
  function remove(name: string, index: number) {
    const next = { ...keys, [name]: keys[name].filter((_, position) => position !== index) }
    if (!next[name].length) delete next[name]
    setKeys(next)
  }
  function edit(name: string, index: number, property: 'frame' | 'value' | 'curve', value: number | string) {
    setKeys({ ...keys, [name]: keys[name].map((point, position) => position === index ? { ...point, [property]: value } : point) })
  }
  const sorted = Object.fromEntries(Object.entries(keys).map(([name, points]) => [name, [...points].sort((a, b) => a.frame - b.frame)]))
  /** From this key to the next one in time. */
  function stretchOf(name: string, index: number) {
    const from = keys[name][index]
    const to = sorted[name].find(point => point.frame > from.frame)
    return to ? { from: written(from.value), to: written(to.value), frames: to.frame - from.frame, now: null } : null
  }
  return <details className="finish-details" open>
    <summary>Quadros-chave</summary>
    <input type="hidden" name="finishKeys" value={JSON.stringify(sorted)} />
    {single && <p>Trechos com mais de {capabilities.maxAnimatedTitle} quadros aceitam um valor fixo por parâmetro do título.</p>}
    <div className="assembly-pair">
      <label>Parâmetro do quadro-chave<select value={parameter} onChange={event => setParameter(event.target.value)}>
        {options(Object.keys(parameters))}
      </select></label>
      <button type="button" className="secondary" disabled={(keys[parameter]?.length ?? 0) >= max}
        onClick={add}>Adicionar quadro-chave</button>
    </div>
    {Object.entries(keys).map(([name, points]) => <fieldset key={name} className="finish-keys">
      <legend>{names[name]}</legend>
      {points.map((point, index) => <div className="finish-key" key={index}>
        <label>{frameLabel}<input type="number" min={0} max={length - 1} value={point.frame} required
          onChange={event => edit(name, index, 'frame', Number(event.target.value))} /></label>
        <label>Valor ({unitNames[parameters[name].unit] ?? parameters[name].unit})<input type="number" step="any" required
          min={parameters[name].min} max={parameters[name].max} value={point.value}
          onChange={event => edit(name, index, 'value', Number(event.target.value))} /></label>
        <SequenceCurveField label="Curva até a próxima chave" value={point.curve} simple={capabilities.curves} shapes={shapes} stretch={stretchOf(name, index)}
          onChange={curve => edit(name, index, 'curve', curve)} />
        <button type="button" className="mini-button" aria-label={`Remover quadro-chave ${index + 1} de ${names[name]}`}
          onClick={() => remove(name, index)}>Remover</button>
      </div>)}
    </fieldset>)}
  </details>
}

function NumberField({ label, name, initial, min, max, step = 'any' }: {
  label: string; name: string; initial: number; min: number; max: number; step?: number | 'any'
}) {
  return <label>{label}<input name={name} type="number" min={min} max={max} step={step} defaultValue={initial} required /></label>
}
