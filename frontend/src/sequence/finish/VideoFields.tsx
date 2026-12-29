import { useState } from 'react'
import NumberField from '../base/NumberField'
import SequenceFramingFields from '../framing/SequenceFramingFields'
import { TimeField } from '../base/SequenceTimeFields'
import { oldColors } from '../../color/sequenceColor'
import { useSequenceScreen } from '../base/useSequenceScreen'
import type { FinishCapabilities, FinishKeys, Segment, VideoFinish } from '../base/sequenceAssembly'
import ToolChoices from '../tools/ToolChoices'
import type { FormFocus, ToolId } from '../tools/tools'
import { toolOf } from '../tools/tools'
import { namedOptions } from './finishNames'
import Keyframes from './Keyframes'

type Shared = { focus?: FormFocus; preset?: string; segment: Segment; projectId: string; capabilities: FinishCapabilities; length: number }
const drawn = (value: string) => ({ value, label: toolOf(value)?.name ?? value, ...(toolOf(value) && { example: value as ToolId }) })
const liveNames = (live: NonNullable<VideoFinish['live']>) => [
  Object.values(live).some(item => item.repeat) && 'a repetição', Object.values(live).some(item => item.wobble) && 'o tremor',
].filter(Boolean).join(' e ')

/**
 * A ready choice is about how the picture is on the screen, and one press saves it: the zoom, the borders, the way in and the colour of the segment stay.
 * Only what another ready choice had put there leaves with it.
 */
function withPreset(settings: VideoFinish | undefined, name: string, presets: FinishCapabilities['videoPresets']): VideoFinish | undefined {
  const preset = presets[name]
  if (!preset) return settings
  const same = (one?: FinishKeys[string], other?: FinishKeys[string]) => JSON.stringify(one?.map(({ value }) => value)) === JSON.stringify(other?.map(({ value }) => value))
  const own = Object.entries(settings?.keys ?? {}).filter(([key, points]) => !Object.values(presets).some(({ keys }) => keys?.[key] && same(keys[key], points)))
  return { ...settings, fit: preset.fit, background: preset.background, keys: { ...Object.fromEntries(own), ...preset.keys } }
}

/** The picture of a segment. One operation takes all of it, so the parts that the person did not open go along closed, as they are. */
export default function VideoFields({ focus, preset: asked, segment, projectId, capabilities, initial, length, offset, keyExtent, colourMoves }: Shared & {
  initial?: VideoFinish; offset: number; keyExtent: number; colourMoves: boolean
}) {
  const [preset, setPreset] = useState(focus === 'fit' && asked ? asked : '')
  const current = withPreset(initial, preset, capabilities.videoPresets)
  const preserveClock = (!preset || colourMoves || Object.keys(current?.keys ?? {}).length > 0) && (offset !== 0 || keyExtent > length)
  return <>
    {(focus === 'fit' || !focus) && <ToolChoices legend="Encaixe na tela" name="videoPreset" value={preset} onChange={setPreset}
      choices={[{ value: '', label: 'Como está agora' }, ...Object.keys(capabilities.videoPresets).map(drawn)]} />}
    {preserveClock && <>
      <input type="hidden" name="preserveClock" value="true" />
      {offset >= 0 && <p>Este trecho foi aparado. Os pontos marcados antes do começo aparecem com tempo negativo e continuam valendo, para o movimento não mudar.</p>}
    </>}
    <VideoParameters key={preset} focus={focus} preset={asked} segment={segment} projectId={projectId} offset={preserveClock ? offset : 0} settings={current} keys={current?.keys ?? {}}
      capabilities={capabilities} length={length} keyExtent={preserveClock ? keyExtent : length} />
  </>
}

function VideoParameters({ focus, preset, segment, projectId, offset, settings, keys, capabilities, length, keyExtent }: Shared & {
  offset: number; settings?: VideoFinish; keys: FinishKeys; keyExtent: number
}) {
  const [transition, setTransition] = useState(focus === 'transition' && preset !== undefined ? preset : settings?.transition?.kind ?? '')
  const [moving, setMoving] = useState(focus === 'framing' || (focus !== 'crop' && Boolean(settings?.framing)))
  // The horizontal has no fit or background of its own to start from: left out, the API takes the choice of the sequence, or asks.
  const { limits } = useSequenceScreen()
  const inherited = limits && <option value="">O da montagem</option>
  // The API takes the colour of the segment or the three old controls, never both.
  const isOld = (name: string) => (oldColors as readonly string[]).includes(name)
  const withoutOld = <T,>(group: Record<string, T>) => (settings?.grade ? Object.fromEntries(Object.entries(group).filter(([name]) => !isOld(name))) : group)
  return <>
    <details className="finish-details" open={focus === 'fit' || focus === 'blur' || !focus}><summary>Encaixe, fundo e desfoque</summary>
      <div className="assembly-pair">
        <label>A imagem<select name="fit" defaultValue={settings?.fit ?? (limits ? '' : 'fit')}>
          {inherited}<option value="fit">Aparece inteira</option><option value="fill">Enche a tela</option>
        </select></label>
        <label>Fundo<select name="background" defaultValue={settings?.background ?? (limits ? '' : 'blur')}>
          {inherited}<option value="blur">Desfocado</option><option value="black">Preto</option><option value="transparent">Nenhum: mostra a faixa de baixo</option>
        </select></label>
      </div>
      <NumberField label="Desfocar a imagem (0 é nada, 16 é o máximo)" name="blur" initial={settings?.blur ?? 0} min={0} max={16} />
    </details>
    <details className="finish-details" open={focus === 'crop' || focus === 'framing'}><summary>Pedaço da gravação que aparece</summary>
      <label>Recorte<select value={moving ? 'framing' : 'edges'} onChange={event => setMoving(event.target.value === 'framing')}>
        <option value="edges">Fixo: corta as bordas</option><option value="framing">Janela que anda pela gravação</option>
      </select></label>
      {moving ? <SequenceFramingFields initial={settings?.framing} capabilities={capabilities.framing} segment={segment} projectId={projectId}
        offset={offset} length={length} extent={keyExtent} curves={capabilities.curves} shapes={capabilities.motion.curves} />
        : <><p>De 0 a 0,9: 0,1 tira um décimo da imagem daquele lado.</p>
          <div className="assembly-pair">{([['left', 'Esquerda'], ['right', 'Direita'], ['top', 'Em cima'], ['bottom', 'Embaixo']] as const)
            .map(([name, label]) => <NumberField key={name} label={label} name={name} initial={settings?.crop?.[name] ?? 0} min={0} max={.9} />)}</div></>}
    </details>
    <details className="finish-details" open={focus === 'transition'}><summary>Como este trecho entra</summary>
      <ToolChoices legend="Transição com o trecho anterior" name="transition" value={transition} disabled={length < 2} onChange={setTransition}
        choices={[{ ...drawn('cut'), value: '' }, ...capabilities.transitions.map(drawn)]} />
      {transition && length >= 2 && <div className="assembly-pair">
        <TimeField label="Dura" name="transitionFrames" min={2} max={Math.min(length, capabilities.maxTransition)} initial={settings?.transition?.frames ?? Math.min(length, 12)} />
        <label>Ritmo<select name="transitionCurve" defaultValue={settings?.transition?.curve ?? 'ease-in-out'}>{namedOptions(capabilities.curves)}</select></label>
      </div>}
    </details>
    {settings?.live && <label className="assembly-check"><input name="live" type="checkbox" value={JSON.stringify(settings.live)} defaultChecked />
      {' '}Manter {liveNames(settings.live)}</label>}
    {settings?.grade && <>
      <input type="hidden" name="grade" value={JSON.stringify(settings.grade)} />
      <p>A cor deste trecho está na área «Cor» e fica como está.</p>
    </>}
    <Keyframes parameters={withoutOld(capabilities.video)} initial={withoutOld(keys)} capabilities={capabilities} length={keyExtent} offset={offset}
      shapes={capabilities.motion.curves} open={focus === 'motion'} />
  </>
}
