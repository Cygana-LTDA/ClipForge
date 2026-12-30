import { useMemo } from 'react'
import type { ReactNode } from 'react'
import ToolIcon from '../sequence/tools/ToolIcon'
import type { ToolIconName } from '../sequence/tools/toolIcons'
import { ColorKeys, MoveButton } from './ColorControl'
import ColorCopy from './ColorCopy'
import ColorCurves from './ColorCurves'
import ColorEffects from './ColorEffects'
import ColorExport from './ColorExport'
import ColorFiles from './ColorFiles'
import { Controls, LayerHeader, Layers, StyleControls } from './ColorLayers'
import ColorMask from './ColorMask'
import ColorMesh from './ColorMesh'
import ColorRecording from './ColorRecording'
import ColorWheels from './ColorWheels'
import { maskNames } from './sequenceColorMask'
import type { ColorDesk } from './useColorDesk'
import { autoTasks } from './sequenceColorAuto'
import type { FinishParameter } from '../sequence/base/sequenceAssembly'
import { ADJUST, addLayer, adjustGroups, controlName, isConversion, isMoving, isOfOneColour, layerId, layerTitle, newLayer, oldCurves, STRENGTH, toggleMoving, ungrouped } from './sequenceColor'
import type { ColorLayer } from './sequenceColor'

export type GroupName = 'light' | 'skin' | 'one' | 'part' | 'tint' | 'curves' | 'style' | 'film' | 'match' | 'convert' | 'files' | 'all' | 'time' | 'out'
type Props = { desk: ColorDesk; open: readonly GroupName[]; onOpen: (name: GroupName, on: boolean) => void; canExport: boolean }
const ofOthers = (name: string) => !isOfOneColour(name)
const DEFAULT_CUBES = [17, 33, 65, 129]

/** Everything that the simple controls do not do, by what the person wants (docs/index.html#cor-tela). What is closed is not on the page. */
export default function ColorMore({ desk, open, onOpen, canExport }: Props) {
  const { grade, known, offered, target, layer, style, whole, editingOf, conversions, over: { dropping } } = desk
  const type = known.types[ADJUST]
  const editing = editingOf(target)
  const warper = known.types['color-warper'] && (grade.layers.findLast(item => item.type === 'color-warper' && !item.mask) ?? newLayer('color-warper', grade))
  const styled = style?.type ? grade.layers.findLast(item => item.type === style.type && style.layers.includes(item.id)) : undefined
  const group = (name: GroupName, icon: ToolIconName, title: string, technical: string, content: () => ReactNode) => <Group key={name} icon={icon} title={title} technical={technical} open={open.includes(name)} onOpen={on => onOpen(name, on)}>{content}</Group>
  const restore = desk.hand.held ? () => desk.hand.hand.drop() : undefined
  const refusal = desk.refused?.layer?.type === 'color-warper' ? desk.refused : undefined
  return <div className="color-groups">
    {group('light', 'light', 'Luz e branco em detalhe', 'White Balance', () => <>
      <div className="color-white">
        <button type="button" className="mini-button" aria-pressed={dropping === 'white'} onClick={() => { const on = dropping !== 'white'; desk.over.rest(); if (on) desk.over.setDropping('white') }}>Apontar o branco na imagem</button>
        <p role="status">{(dropping !== 'range' && !desk.over.masked && desk.over.dropNote) || 'Aponte algo que devia ser cinza ou branco.'}</p>
      </div>
      <Controls names={adjustGroups.light} specs={type.values} editing={editing} />
      <Controls names={ungrouped(type)} specs={type.values} editing={editing} />
    </>)}
    {group('skin', 'person', 'Cor da pele', 'Skin Tone', () => <>
      {!whole && <AutoButton desk={desk} task="skin" />}
      <Controls names={adjustGroups.skin} specs={type.values} editing={editing} />
    </>)}
    {group('one', 'drop', 'Mudar só uma cor', 'Hue Curves', () => <>
      {Object.keys(type.curves).some(isOfOneColour) && <ColorCurves key={target.id} layer={target} specs={type.curves} only={isOfOneColour} most={known.maxCurvePoints} old={oldCurves(target, grade, known)} change={editing.change} />}
      {warper && known.types['color-warper'].grids.hue && <section className="color-warp"><h4>Arrastar uma cor <small className="color-technical">Color Warper</small></h4>
        <ColorMesh layer={warper} specs={known.types['color-warper'].grids as { hue: typeof known.types[string]['grids'][string]; saturation: typeof known.types[string]['grids'][string] }} refusal={refusal?.text ?? ''} refused={refusal?.mesh} change={editingOf(warper).change} onRestore={restore} /></section>}
    </>)}
    {desk.over.masks && group('part', 'window', 'Só uma parte da imagem', 'Masks', () => <Part desk={desk} />)}
    {group('tint', 'color', 'Tingir escuro, meio e claro', 'Color Wheels', () => <ColorWheels {...editing} specs={type.values} />)}
    {group('curves', 'soften', 'Curvas de luz e de cor', 'Curves', () => <ColorCurves key={target.id} layer={target} specs={type.curves} only={ofOthers} most={known.maxCurvePoints} old={oldCurves(target, grade, known)} change={editing.change} />)}
    {styled && group('style', 'star', `Regular o estilo «${layerTitle(styled)}»`, '', () => <OneLayer desk={desk} layer={styled} />)}
    {group('film', 'still', 'Acabamento de filme', 'Halation, Film Grain', () => <ColorEffects grade={grade} known={known} whole={whole} sequence={whole ? null : desk.wholeSaved} onChange={desk.put} />)}
    {!whole && group('match', 'compare', 'Igualar e copiar', 'Color Match', () => <><AutoButton desk={desk} task="match" />{desk.copies.length > 0 && <ColorCopy desk={desk} />}</>)}
    {!whole && group('convert', 'camera', 'Converter a gravação', 'HDR, Log', () => <>
      <Recorded desk={desk} onFiles={() => onOpen('files', true)} />
      {conversions.filter(item => known.types[item.type]).map(item => <OneLayer key={item.id} desk={desk} layer={item} />)}
    </>)}
    {known.types.lut && group('files', 'package', 'Arquivos de cor', 'LUT', () => <ColorFiles library={desk.library} grade={grade} known={known} whole={whole} maxFileBytes={desk.capabilities.gradeUse?.lut.maxBytes ?? 2 ** 26}
      onUse={entry => { const entered = desk.entered(entry, grade); desk.put(addLayer(grade, entered, known)); desk.choose(entered.id); onOpen('all', true) }} />)}
    {group('all', 'layers', 'Tudo o que está aplicado', 'Layers', () => <>
      <Layers grade={grade} known={offered} chosen={layer?.id} refused={desk.refused?.layer?.id} onChoose={desk.choose} onChange={(next, id) => { desk.put(next); if (id) desk.choose(id) }} onLibrary={() => onOpen('files', true)} />
      {layer && (known.types[layer.type] ? <OneLayer key={layer.id} desk={desk} layer={layer} named /> : <p>Esta versão da tela não conhece o tipo «{layer.type}». Ele fica como está.</p>)}
    </>)}
    {group('time', 'clock', 'Mudar com o tempo', 'Keyframes', () => <Timed desk={desk} layer={layer ?? target} />)}
    {group('out', 'export', 'Levar para outro programa', '.cube', () => <ColorExport path={desk.path} grade={desk.changed} clock={desk.clock} frame={whole ? desk.at : desk.frame} sizes={desk.capabilities.gradeUse?.cubeSizes ?? DEFAULT_CUBES}
      name={fileName(whole ? 'cor do vídeo' : `cor ${desk.segment.label}`)} disabled={!canExport} />)}
  </div>
}
const fileName = (text: string) => layerId(text, []).slice(0, 60)

function Group({ icon, title, technical, open, onOpen, children }: { icon: ToolIconName; title: string; technical: string; open: boolean; onOpen: (on: boolean) => void; children: () => ReactNode }) {
  return <details className="color-group" open={open} onToggle={event => { if (event.target === event.currentTarget && event.currentTarget.open !== open) onOpen(event.currentTarget.open) }}>
    <summary><ToolIcon name={icon} /><span>{title}{technical && <small className="color-technical"> {technical}</small>}</span></summary>
    {open && <div>{children()}</div>}
  </details>
}

function AutoButton({ desk: { auto }, task }: { desk: ColorDesk; task: 'match' | 'skin' }) {
  return <div className="color-auto-button"><button type="button" className="secondary" onClick={() => auto.open(task)}><ToolIcon name={task === 'skin' ? 'person' : 'compare'} />{autoTasks[task].title}</button>
    <small>{autoTasks[task].about}</small></div>
}

export function Recorded({ desk, onFiles }: { desk: ColorDesk; onFiles: () => void }) {
  return <ColorRecording recording={desk.recording} conversions={desk.conversions} others={desk.convertible.length} skipped={desk.others.filter(item => item.reason).map(item => `${desk.numbered(item.id)}: ${item.reason}`)}
    onAll={() => void desk.convertOthers()} onRetry={desk.readAgain} onLibrary={onFiles} onConvert={(conversion, all) => void desk.convert(conversion, all)} />
}

/** One adjustment by itself: what it is, how it joins the others, its controls and where it acts. */
function OneLayer({ desk, layer, named = false }: { desk: ColorDesk; layer: ColorLayer; named?: boolean }) {
  const { known, refused } = desk
  const type = known.types[layer.type]
  const editing = desk.editingOf(layer)
  return <div className="color-layer">
    <LayerHeader type={type} known={known} editing={editing} />
    {layer.type !== ADJUST ? <StyleControls type={type} known={known} editing={editing} refusal={layer === refused?.layer ? refused.text : ''} refused={refused?.mesh} onRestore={desk.hand.held ? () => desk.hand.hand.drop() : undefined} />
      : named && <p className="color-note">Os controles do alto mudam este ajuste.</p>}
    {named && desk.over.masks && !isConversion(layer, known) && !layer.mask && <p className="color-note">Vale na imagem inteira. Para valer só num pedaço, abra «Só uma parte da imagem» com ele escolhido aqui.</p>}
  </div>
}

/** Where in the picture an adjustment acts. Nothing being chosen in the list, a new one is made for the part, and what was done to the whole picture stays. */
function Part({ desk }: { desk: ColorDesk }) {
  const { grade, layer, known, over: { masks, masked } } = desk
  const chosen = layer && known.types[layer.type] && !isConversion(layer, known) ? layer : undefined
  const fresh = useMemo(() => newLayer(ADJUST, grade), [grade])
  const item = chosen ?? fresh
  const change = (next: ColorLayer) => {
    const kind = next.mask?.parts[0]?.type
    desk.put(desk.placed(chosen || !kind ? next : { ...next, name: maskNames[kind]?.name }))
    if (!chosen) desk.choose(next.id)
  }
  return <>
    {chosen && <div className="color-row"><p className="color-note">Vale para «{layerTitle(chosen)}».</p><button type="button" className="mini-button" onClick={() => desk.choose('')}>{masked ? 'Voltar à imagem inteira' : 'Fazer um ajuste novo só para a parte'}</button></div>}
    <ColorMask layer={item} known={masks!} clock={desk.clock} change={change} offset={desk.offset} length={desk.span.length} start={desk.segment.startFrame} onGo={desk.goTo} justFollowed={desk.over.justFollowed} chosen={desk.over.part} onChoose={desk.over.setPartId}
      drawing={desk.over.drawing} onDrawing={on => { desk.over.setDrawing(on); if (on) { desk.over.setDropping(false); desk.over.setSeesMask(false) } }}
      dropping={desk.over.dropping === 'range'} onDropping={on => { desk.over.setDropping(on && 'range'); desk.over.setDropNote(''); if (on) { desk.over.setDrawing(false); desk.over.setSeesMask(false) } }} dropNote={desk.over.dropping === 'white' ? '' : desk.over.dropNote}
      seen={desk.over.seesMask} onSee={on => { desk.over.setSeesMask(on); if (on) desk.over.rest() }} uncut={desk.over.uncut} onCut={() => void desk.over.cut()} onFollow={withWindow => void desk.over.follow(item === fresh ? { ...fresh, name: 'Rosto' } : item, withWindow)} work={desk.work} />
  </>
}

function Timed({ desk, layer }: { desk: ColorDesk; layer: ColorLayer }) {
  const { known, whole, span, canMove, capabilities } = desk
  const type = known.types[layer.type]
  if (!type) return null
  const editing = desk.editingOf(layer)
  const specs: Record<string, FinishParameter> = { ...type.values, ...(type.takesStrength && { [STRENGTH]: known.strength }) }
  return <>
    <p className="color-note">Marque o losango de um controle, leve o vídeo a outro momento e mude o número: a cor vai de um ao outro.</p>
    {layer.type === ADJUST && <ul className="color-timed">{adjustGroups.simple.filter(name => specs[name]).map(name => <li key={name}>
      <MoveButton name={controlName(name)} moving={isMoving(layer, name)} disabled={!editing.canMove} onClick={() => editing.change(toggleMoving(layer, name, specs[name], desk.clock))} /><span>{controlName(name)}</span></li>)}</ul>}
    <p className="color-note">Os controles dos outros grupos têm o losango ao lado do número.</p>
    <ColorKeys {...editing} offset={span.offset} length={span.length} where={whole ? 'no vídeo' : 'no trecho'} specs={specs} capabilities={capabilities} onGo={desk.goTo} />
    {!canMove && <p className="color-note">Só um trecho de até {Math.round(capabilities.gradeMotion!.maxFrames / 30)} segundos pode ter cor que muda com o tempo. Divida o trecho antes.</p>}
  </>
}
