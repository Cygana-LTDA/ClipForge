import { useRef, useState } from 'react'
import ColorCurves from './ColorCurves'
import ColorMesh from './ColorMesh'
import { ColorControl } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import type { FinishParameter } from '../sequence/base/sequenceAssembly'
import { addLayer, asConversion, blendNames, changeLayer, controlName, duplicateLayer, isConversion, isOn, layerTitle, layerTypeNames, moveLayer, nameLayer, newLayer, removeLayer, setChoice, setEnabled,
  setOption, STRENGTH, typeLabel, typeName } from './sequenceColor'
import type { ColorCapabilities, ColorLayerType, Grade, MeshPoint } from './sequenceColor'

/** The list of the layers and what every layer has (docs/index.html#cor-tela). */
export function Layers({ grade, known, chosen, refused, onChoose, onChange, onLibrary }: {
  grade: Grade; known: ColorCapabilities; chosen?: string
  /** The layer that the server refused. */
  refused?: string; onChoose: (id: string) => void
  /** `id`: the layer to go to. */
  onChange: (grade: Grade, id?: string) => void
  /** Where the imported tables are. */
  onLibrary: () => void
}) {
  const adding = useRef<HTMLDetailsElement>(null)
  const full = grade.layers.length >= known.maxLayers
  const at = grade.layers.findIndex(layer => layer.id === chosen)
  const [up, down] = chosen ? [moveLayer(grade, chosen, -1, known), moveLayer(grade, chosen, 1, known)] : [null, null]
  // A conversion starts from how the recording was made, and an imported table from a file: each has its own place in the panel.
  const offered = Object.entries(known.types).filter(([, type]) => !type.first && Object.values(type.options).every(option => option.choices))
  const add = (type: string) => {
    const layer = newLayer(type, grade)
    onChange(addLayer(grade, layer, known), layer.id)
    adding.current!.open = false
  }
  const remove = () => {
    const next = removeLayer(grade, chosen!)
    onChange(next, next.layers[Math.max(0, at - 1)]?.id)
  }
  return <section className="color-layers" aria-label="Camadas">
    <header><h3>Camadas</h3><small>De cima para baixo, na ordem em que entram</small></header>
    {!grade.layers.length && <p className="color-note">Nenhuma camada: fica sem ajuste de cor.</p>}
    <ol>
      {grade.layers.map(layer => <li key={layer.id} data-chosen={layer.id === chosen || undefined} data-off={!isOn(layer) || undefined}>
        <input type="checkbox" checked={isOn(layer)} aria-label={`Ligar a camada ${layerTitle(layer)}`} onChange={event => onChange(changeLayer(grade, layer.id, item => setEnabled(item, event.target.checked)))} />
        <button type="button" aria-pressed={layer.id === chosen} onClick={() => onChoose(layer.id)}>{layerTitle(layer)}{layerTitle(layer) !== typeName(layer.type) && <small>{typeName(layer.type)}</small>}{layer.id === refused && <small className="color-bad">recusada</small>}</button>
      </li>)}
    </ol>
    <div className="color-row">
      <details className="color-add" ref={adding} onKeyDown={event => { if (event.key === 'Escape' && adding.current?.open) { event.preventDefault(); event.stopPropagation(); adding.current.open = false } }}>
        <summary className="mini-button" aria-disabled={full || undefined}>Adicionar camada</summary>
        {full ? <p>São no máximo {known.maxLayers} camadas.</p> : <ul>
          {offered.map(([type]) => <li key={type}><button type="button" onClick={() => add(type)}>{typeLabel(type)}<small>{layerTypeNames[type]?.about}</small></button></li>)}
          {known.types.lut && <li><button type="button" onClick={() => { adding.current!.open = false; onLibrary() }}>{typeLabel('lut')}<small>Escolha ou importe em «Estilos e LUTs».</small></button></li>}
        </ul>}
      </details>
      <button type="button" className="mini-button" disabled={!up} aria-label="Subir a camada" title="Subir: entra antes" onClick={() => onChange(up!)}>↑</button>
      <button type="button" className="mini-button" disabled={!down} aria-label="Descer a camada" title="Descer: entra depois" onClick={() => onChange(down!)}>↓</button>
      <button type="button" className="mini-button" disabled={at < 0 || full} onClick={() => { const next = duplicateLayer(grade, chosen!); onChange(next, next.layers[at + 1].id) }}>Duplicar</button>
      <button type="button" className="mini-button" disabled={at < 0} onClick={remove}>Apagar</button>
    </div>
  </section>
}

/** A layer's name, strength and way of joining the others. Where in the picture it acts is the block after this one (ColorMask.tsx). */
export function LayerHeader({ type, known, editing }: { type: ColorLayerType; known: ColorCapabilities; editing: LayerEditing }) {
  const { layer, change } = editing
  const [typed, setTyped] = useState<string | null>(null)
  const rename = () => {
    if (typed !== null) change(nameLayer(layer, typed, known.maxLayerName))
    setTyped(null)
  }
  if (type.first) return <p className="color-note">{layerTypeNames[layer.type]?.about ?? ''} Fica antes das outras camadas, vale por inteiro e não se anima.</p>
  const converts = isConversion(layer, known)
  return <details className="color-blend">
    <summary>{converts ? 'Nome da LUT' : 'Nome, força e mistura'}</summary>
    <label>Nome da camada<input value={typed ?? layerTitle(layer)} maxLength={known.maxLayerName} onChange={event => setTyped(event.target.value)} onBlur={rename}
      onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); rename() } }} /></label>
    {type.takesStrength && !converts && <ColorControl {...editing} name={STRENGTH} spec={known.strength} />}
    {converts ? <p className="color-note">Uma LUT técnica converte a gravação: vale por inteiro, na imagem toda, sem mistura nem máscara.</p> : <div className="color-pair">
      <label>Modo de mistura<select value={layer.blend ?? known.blends[0]} onChange={event => change(setChoice(layer, 'blend', event.target.value, known.blends[0]))}>
        {known.blends.map(blend => <option key={blend} value={blend}>{blendNames[blend] ?? blend}</option>)}
      </select></label>
      <label className="assembly-check"><input type="checkbox" checked={(layer.input ?? known.inputs[0]) !== known.inputs[0]}
        onChange={event => change(setChoice(layer, 'input', event.target.checked ? known.inputs[1] : known.inputs[0], known.inputs[0]))} />
        <span>Ler a imagem original<small> como saiu da última conversão acima, sem as outras camadas</small></span></label>
    </div>}
  </details>
}

export function Controls({ names, specs, editing }: { names: readonly string[]; specs: Record<string, FinishParameter>; editing: LayerEditing }) {
  return <div className="color-controls">{names.filter(name => specs[name]).map(name => <ColorControl key={name} {...editing} name={name} spec={specs[name]} />)}</div>
}

/** Every type but the correction: what the API says it has becomes fields, so a new one needs nothing here. */
export function StyleControls({ type, known, editing, refusal, refused, onRestore }: { type: ColorLayerType; known: ColorCapabilities; editing: LayerEditing; refusal: string; refused?: MeshPoint; onRestore?: () => void }) {
  const { layer, change } = editing
  const { hue, saturation } = type.grids
  // What a change of role took away. It is said here because the controls that would show it are gone with it.
  const [left, setLeft] = useState<string[]>([])
  function choose(name: string, choice: string | null) {
    const made = asConversion(setOption(layer, name, choice), known)
    setLeft(made.left)
    change(made.layer)
  }
  return <>
    {Object.entries(type.options).map(([name, { choices }]) => choices && <label key={name}>{controlName(name)}
      <select value={layer.options?.[name] ?? choices[0]} onChange={event => choose(name, event.target.value === choices[0] && layer.options?.[name] === undefined ? null : event.target.value)}>
        {choices.map(choice => <option key={choice} value={choice}>{controlName(choice)}</option>)}
      </select></label>)}
    {left.length > 0 && isConversion(layer, known) && <p className="color-note" role="status">Uma LUT técnica converte a imagem toda. Por isso {left.length === 1 ? 'saiu' : 'saíram'} desta camada: {left.join(', ')}. «Desfazer» traz de volta.</p>}
    <Controls names={Object.keys(type.values)} specs={type.values} editing={editing} />
    {Object.keys(type.curves).length > 0 && <ColorCurves layer={layer} specs={type.curves} most={known.maxCurvePoints} change={change} />}
    {hue && saturation && <ColorMesh layer={layer} specs={{ hue, saturation }} refusal={refusal} refused={refused} change={change} onRestore={onRestore} />}
  </>
}
