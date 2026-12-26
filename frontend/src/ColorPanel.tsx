import { useEffect, useMemo, useRef, useState } from 'react'
import ColorCurves from './ColorCurves'
import ColorMesh from './ColorMesh'
import ColorPreview from './ColorPreview'
import ColorWheels from './ColorWheels'
import { ColorControl, ColorKeys } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import { gestureOf, isTyped, record, redo, seal, startHistory, undo } from './animation/documentHistory'
import { request } from './projectMedia'
import { pickWhite } from './sequenceColorApi'
import type { FinishCapabilities, FinishParameter, Operation, SequenceDocument, VideoFinish } from './sequenceAssembly'
import { currentFinish } from './sequenceFinishForm'
import { useSequenceScreen } from './useSequenceScreen'
import { ADJUST, addLayer, adjustGroups, blendNames, changeLayer, colorOperation, controlName, copyRefusal, cutFinish, duplicateLayer, emptyGrade, gradeToSave, isOn, layerId,
  layerTitle, layerTypeNames, lengthOf, moveLayer, newLayer, oldColors, removeLayer, setChoice, setEnabled, setOption, setValue, shiftGrade, STRENGTH, typeLabel, typeName,
  ungrouped, usesOldColors, written } from './sequenceColor'
import type { ColorCapabilities, ColorLayer, ColorLayerType, Grade } from './sequenceColor'

type Props = {
  path: string; revisionId: string; document: SequenceDocument; segmentId: string; capabilities: FinishCapabilities & { grade: ColorCapabilities }
  /** Operations already in the batch, which the document does not show. */
  batch: Operation[]; most: number
  /** Writes a new version with these operations only; the answer is why it did not. */
  onSave: (operations: Operation[]) => Promise<string>
  onStage: (operations: Operation[]) => void
  onClose: () => void
}

/** A cut keeps its framing in its own revision, and the first finishing of the segment has to repeat it. */
async function framingOf(document: SequenceDocument, segmentId: string, batch: Operation[], screen: { width: number; height: number }): Promise<VideoFinish | undefined> {
  const segment = document.segments.find(item => item.id === segmentId)
  if (!segment?.editRevisionId || !segment.clipId || currentFinish('finish-video', document, segmentId, batch)) return undefined
  const revisions = await request<{ id: string; document: Parameters<typeof cutFinish>[0] }[]>(`/clips/${segment.clipId}/edit-revisions`)
  const saved = revisions.find(revision => revision.id === segment.editRevisionId)
  if (!saved) throw new Error('A versão do corte deste trecho não foi encontrada, e sem ela o enquadramento se perderia.')
  return cutFinish(saved.document, screen, document.original)
}

const tabs = [['light', 'Luz e branco'], ['wheels', 'Rodas'], ['curves', 'Curvas'], ['intensity', 'Cor']] as const
type Tab = typeof tabs[number][0]

/** The colour of a segment, over the whole window (docs/index.html#cor-tela). Every number that leaves here goes in the document, and the server makes the colour. */
export default function ColorPanel({ path, revisionId, document: sequence, segmentId, capabilities, batch, most, onSave, onStage, onClose }: Props) {
  const { grade: known } = capabilities
  const { format } = useSequenceScreen()
  const dialog = useRef<HTMLDialogElement>(null)
  const current = useMemo(() => currentFinish('finish-video', sequence, segmentId, batch), [sequence, segmentId, batch])
  const segment = sequence.segments.find(item => item.id === segmentId)!
  const offset = current?.offset ?? 0
  const length = lengthOf(segment)
  const opened = current?.settings.grade ?? null
  const [history, setHistory] = useState(() => startHistory(JSON.stringify(opened?.layers.length ? opened : addLayer(emptyGrade(known), newLayer(ADJUST, emptyGrade(known)), known))))
  const grade = useMemo(() => JSON.parse(history.present) as Grade, [history.present])
  const kept = useMemo(() => gradeToSave(grade), [grade])
  const text = useMemo(() => kept && JSON.stringify(kept), [kept])
  const [chosen, setChosen] = useState(() => grade.layers.at(-1)?.id ?? '')
  const [tab, setTab] = useState<Tab>('light')
  const [frame, setFrame] = useState(0)
  const [leftOld, setLeftOld] = useState(false)
  const [refusal, setRefusal] = useState('')
  const [accepted, setAccepted] = useState<string | null>(null)
  const [dropping, setDropping] = useState(false)
  const [dropNote, setDropNote] = useState('')
  const [copies, setCopies] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const reading = useRef<AbortController | null>(null)

  const hasOld = usesOldColors(current?.settings) && !opened && !leftOld
  // The last layer can be taken away too: then there is none.
  const layer = grade.layers.find(item => item.id === chosen) ?? grade.layers.at(-1)
  const changed = text !== (opened ? JSON.stringify(opened) : null)
  const dirty = changed || copies.length > 0
  const clock = offset + frame
  const canMove = !capabilities.gradeMotion || length <= capabilities.gradeMotion.maxFrames
  const others = sequence.segments.filter(item => item.id !== segmentId)

  useEffect(() => { dialog.current?.showModal() }, [])
  useEffect(() => () => reading.current?.abort(), [])
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const put = (next: Grade) => { setError(''); setHistory(now => record(now, JSON.stringify(next), gestureOf(document.activeElement))) }
  const change = (next: ColorLayer) => put(changeLayer(grade, layer?.id ?? '', () => next))
  const close = () => { if (!busy && (!dirty || window.confirm('Descartar as alterações não salvas?'))) onClose() }

  async function finish(action: 'save' | 'stage') {
    setBusy(true)
    setError('')
    try {
      const operations: Operation[] = changed ? [colorOperation(sequence, segmentId, batch, kept, await framingOf(sequence, segmentId, batch, format))] : []
      for (const id of copies) {
        const there = currentFinish('finish-video', sequence, id, batch)?.offset ?? 0
        operations.push(colorOperation(sequence, id, batch, kept && shiftGrade(kept, there - offset), await framingOf(sequence, id, batch, format)))
      }
      if (operations.length > most) throw new Error('O lote tem no máximo 50 operações. Aplique o que já está nele, ou copie a cor para menos trechos.')
      if (action === 'stage') { onStage(operations); return }
      setError(await onSave(operations))
    } catch (reason) { setError((reason as Error).message) }
    setBusy(false)
  }

  async function drop(pixels: number[][]) {
    if (!layer) return
    const controller = new AbortController()
    reading.current?.abort()
    reading.current = controller
    setDropNote('Lendo o ponto…')
    try {
      const { temperature, tint } = await pickWhite(path, { grade, layer: layer.id, frame: clock, pixels })
      if (controller.signal.aborted) return
      const { values } = known.types[layer.type]
      change(setValue(setValue(layer, 'temperature', temperature, values.temperature, clock), 'tint', tint, values.tint, clock))
      setDropNote(`Temperatura ${written(temperature)} e matiz ${written(tint)}.`)
      setDropping(false)
    } catch (reason) { if (!controller.signal.aborted) setDropNote((reason as Error).message) }
  }

  const blocked = Boolean(refusal) || busy
  const type = layer && known.types[layer.type]
  const editing: LayerEditing | null = layer ? { layer, clock, change, canMove } : null
  const specs = type ? { ...type.values, ...(type.takesStrength && { [STRENGTH]: known.strength }) } : {}
  return <dialog ref={dialog} className="color-panel" aria-labelledby="color-title" onCancel={event => { event.preventDefault(); if (dropping) setDropping(false); else close() }}
    // One drag, or one key held, is one step to undo.
    onPointerUp={() => setHistory(seal)} onKeyUp={event => { if (!isTyped(event.target as Element)) setHistory(seal) }}
    onKeyDown={event => {
      if (!(event.ctrlKey || event.metaKey) || isTyped(event.target as Element)) return
      const key = event.key.toLowerCase()
      if (key !== 'z' && key !== 'y') return
      event.preventDefault()
      setHistory(key === 'y' || event.shiftKey ? redo : undo)
    }}>
    <header className="color-header">
      <h2 id="color-title">Cor <small>{segment.label} · {(length / 30).toFixed(1).replace('.', ',')} s</small></h2>
      <div className="color-row">
        <button type="button" className="mini-button" disabled={!history.past.length || busy} onClick={() => setHistory(undo)}>Desfazer</button>
        <button type="button" className="mini-button" disabled={!history.future.length || busy} onClick={() => setHistory(redo)}>Refazer</button>
      </div>
      <p role="status">{busy ? 'Gravando…' : refusal ? 'Cor recusada: a imagem mostra a última aceita' : dirty ? 'Alterações não gravadas' : 'Sem alterações'}</p>
      <div className="color-row color-actions">
        <button type="button" className="secondary" disabled={busy} onClick={close}>Fechar</button>
        <button type="button" className={batch.length ? 'primary' : 'secondary'} disabled={!dirty || blocked || hasOld} onClick={() => void finish('stage')}
          title="Junta com as outras operações da montagem, para gravar tudo de uma vez">Adicionar ao lote</button>
        {!batch.length && <button type="button" className="primary" disabled={!dirty || blocked || hasOld} onClick={() => void finish('save')}>Gravar nova versão</button>}
      </div>
    </header>
    {error && <p role="alert" className="color-error">{error}</p>}
    <div className="color-body">
      <ColorPreview path={path} revisionId={revisionId} segment={segment} item={itemOf(sequence, segmentId)} frame={frame} onFrame={value => setFrame(Math.min(length - 1, Math.max(0, value)))} offset={offset} grade={text}
        dropping={dropping} onDrop={pixels => void drop(pixels)} onCancelDrop={() => { setDropping(false); setDropNote('') }}
        onAnswer={(answered, reason) => { setRefusal(reason); if (!reason) setAccepted(answered) }} />
      <div className="color-side-panel">
        {hasOld ? <OldColors settings={current!.settings} onLeave={() => setLeftOld(true)} onClose={onClose} /> : <>
          {leftOld && <OldNumbers settings={current!.settings} />}
          <Layers grade={grade} known={known} chosen={layer?.id} onChoose={id => { setChosen(id); setDropping(false) }} onChange={(next, id) => { put(next); if (id) setChosen(id) }} />
          {layer && !type && <p>Esta versão da tela não conhece o tipo «{layer.type}». A camada fica como está.</p>}
          {refusal && layer?.type !== 'color-warper' && <div className="color-refusal" role="alert"><p>{refusal}</p>
            {accepted && <button type="button" className="mini-button" onClick={() => put(JSON.parse(accepted) as Grade)}>Voltar à última cor aceita</button>}</div>}
          {layer && type && editing && <div className="color-layer" key={layer.id}>
            <LayerHeader layer={layer} type={type} grade={grade} known={known} editing={editing} onRename={id => { put(changeLayer(grade, layer.id, item => ({ ...item, id }))); setChosen(id) }} />
            {layer.type === ADJUST ? <>
              <div className="color-tabs" role="group" aria-label="Controles da correção">
                {tabs.map(([key, label]) => <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>{label}</button>)}
              </div>
              {tab === 'light' && <>
                <div className="color-white">
                  <button type="button" className="mini-button" aria-pressed={dropping} onClick={() => { setDropping(!dropping); setDropNote('') }}>Conta-gotas do branco</button>
                  <p role="status">{dropNote || 'Aponte algo que devia ser cinza ou branco.'}</p>
                </div>
                <Controls names={adjustGroups.white} specs={type.values} editing={editing} />
                <Controls names={adjustGroups.light} specs={type.values} editing={editing} />
              </>}
              {tab === 'wheels' && <ColorWheels {...editing} specs={type.values} />}
              {tab === 'curves' && <ColorCurves layer={layer} specs={type.curves} most={known.maxCurvePoints} change={change} />}
              {tab === 'intensity' && <Controls names={[...adjustGroups.intensity, ...ungrouped(type)]} specs={type.values} editing={editing} />}
            </> : <StyleControls type={type} known={known} editing={editing} refusal={refusal} onRestore={accepted ? () => put(JSON.parse(accepted) as Grade) : undefined} />}
            <ColorKeys {...editing} offset={offset} length={length} specs={specs} capabilities={capabilities} onGo={setFrame} />
            {!canMove && <p className="color-note">Só um trecho de até {Math.round(capabilities.gradeMotion!.maxFrames / 30)} segundos pode ter a cor animada. Divida o trecho para animar.</p>}
          </div>}
          {others.length > 0 && <details className="color-copy">
            <summary>Copiar esta cor para outros trechos</summary>
            <p>A cor destes trechos é trocada por esta quando você gravar.</p>
            {others.map(other => {
              const reason = copyRefusal(sequence, other.id, batch, kept, offset)
              return <label key={other.id} className="assembly-check"><input type="checkbox" checked={copies.includes(other.id) && !reason} disabled={Boolean(reason)}
                onChange={event => setCopies(event.target.checked ? [...copies, other.id] : copies.filter(id => id !== other.id))} />
                <span>{sequence.segments.indexOf(other) + 1} · {other.label}{reason && <small> ({reason})</small>}</span></label>
            })}
          </details>}
        </>}
      </div>
    </div>
  </dialog>
}

/** The item of the timeline that shows a segment, whatever its track. */
function itemOf(document: SequenceDocument, segmentId: string) {
  for (const track of document.tracks) if (track.kind === 'video') {
    const item = track.items.find(candidate => candidate.segmentId === segmentId && !candidate.assetId)
    if (item) return { trackId: track.id, itemId: item.id }
  }
  return null
}

function Controls({ names, specs, editing }: { names: readonly string[]; specs: Record<string, FinishParameter>; editing: LayerEditing }) {
  return <div className="color-controls">{names.filter(name => specs[name]).map(name => <ColorControl key={name} {...editing} name={name} spec={specs[name]} />)}</div>
}

/** Every other type: what the API says it has becomes fields, so a new one needs nothing here. */
function StyleControls({ type, known, editing, refusal, onRestore }: { type: ColorLayerType; known: ColorCapabilities; editing: LayerEditing; refusal: string; onRestore?: () => void }) {
  const { layer, change } = editing
  const { hue, saturation } = type.grids
  return <>
    {Object.entries(type.options).map(([name, { choices }]) => choices ? <label key={name}>{controlName(name)}
      <select value={layer.options?.[name] ?? choices[0]} onChange={event => change(setOption(layer, name, event.target.value === choices[0] && layer.options?.[name] === undefined ? null : event.target.value))}>
        {choices.map(choice => <option key={choice} value={choice}>{controlName(choice)}</option>)}
      </select></label> : <p key={name} className="color-note">{controlName(name)}: <code>{layer.options?.[name] ?? 'não informado'}</code></p>)}
    <Controls names={Object.keys(type.values)} specs={type.values} editing={editing} />
    {Object.keys(type.curves).length > 0 && <ColorCurves layer={layer} specs={type.curves} most={known.maxCurvePoints} change={change} />}
    {hue && saturation && <ColorMesh layer={layer} specs={{ hue, saturation }} refusal={refusal} change={change} onRestore={onRestore} />}
  </>
}

function LayerHeader({ layer, type, grade, known, editing, onRename }: {
  layer: ColorLayer; type: ColorLayerType; grade: Grade; known: ColorCapabilities; editing: LayerEditing; onRename: (id: string) => void
}) {
  const [name, setName] = useState(layerTitle(layer))
  const rename = () => {
    const id = layerId(name, grade.layers.filter(item => item !== layer).map(item => item.id))
    // Typing the same words again is not a change.
    if (name.trim() && name.trim() !== layerTitle(layer) && id !== layer.id) onRename(id)
    else setName(layerTitle(layer))
  }
  if (type.first) return <p className="color-note">{layerTypeNames[layer.type]?.about ?? ''} Fica antes das outras camadas e vale por inteiro.</p>
  return <details className="color-blend">
    <summary>Nome, força e mistura</summary>
    <label>Nome da camada<input value={name} maxLength={60} onChange={event => setName(event.target.value)} onBlur={rename}
      onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); rename() } }} /></label>
    {type.takesStrength && <ColorControl {...editing} name={STRENGTH} spec={known.strength} />}
    <div className="color-pair">
      <label>Modo de mistura<select value={layer.blend ?? known.blends[0]} onChange={event => editing.change(setChoice(layer, 'blend', event.target.value, known.blends[0]))}>
        {known.blends.map(blend => <option key={blend} value={blend}>{blendNames[blend] ?? blend}</option>)}
      </select></label>
      <label className="assembly-check"><input type="checkbox" checked={(layer.input ?? known.inputs[0]) !== known.inputs[0]}
        onChange={event => editing.change(setChoice(layer, 'input', event.target.checked ? known.inputs[1] : known.inputs[0], known.inputs[0]))} />
        <span>Ler a imagem original<small> em vez do resultado das camadas acima</small></span></label>
    </div>
  </details>
}

function Layers({ grade, known, chosen, onChoose, onChange }: {
  grade: Grade; known: ColorCapabilities; chosen?: string; onChoose: (id: string) => void
  /** `id`: the layer to go to. */
  onChange: (grade: Grade, id?: string) => void
}) {
  const adding = useRef<HTMLDetailsElement>(null)
  const full = grade.layers.length >= known.maxLayers
  const at = grade.layers.findIndex(layer => layer.id === chosen)
  const [up, down] = chosen ? [moveLayer(grade, chosen, -1, known), moveLayer(grade, chosen, 1, known)] : [null, null]
  // A conversion of the recording and an imported table start from a file or from how it was recorded, which this list cannot ask.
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
    {!grade.layers.length && <p className="color-note">Nenhuma camada: o trecho fica sem ajuste de cor.</p>}
    <ol>
      {grade.layers.map(layer => <li key={layer.id} data-chosen={layer.id === chosen || undefined} data-off={!isOn(layer) || undefined}>
        <input type="checkbox" checked={isOn(layer)} aria-label={`Ligar a camada ${layerTitle(layer)}`} onChange={event => onChange(changeLayer(grade, layer.id, item => setEnabled(item, event.target.checked)))} />
        <button type="button" aria-pressed={layer.id === chosen} onClick={() => onChoose(layer.id)}>{layerTitle(layer)}{layerTitle(layer) !== typeName(layer.type) && <small>{typeName(layer.type)}</small>}</button>
      </li>)}
    </ol>
    <div className="color-row">
      <details className="color-add" ref={adding} onKeyDown={event => { if (event.key === 'Escape' && adding.current?.open) { event.preventDefault(); event.stopPropagation(); adding.current.open = false } }}>
        <summary className="mini-button" aria-disabled={full || undefined}>Adicionar camada</summary>
        {full ? <p>São no máximo {known.maxLayers} camadas.</p> : <ul>
          {offered.map(([type]) => <li key={type}><button type="button" onClick={() => add(type)}>{typeLabel(type)}<small>{layerTypeNames[type]?.about}</small></button></li>)}
        </ul>}
      </details>
      <button type="button" className="mini-button" disabled={!up} aria-label="Subir a camada" title="Subir: entra antes" onClick={() => onChange(up!)}>↑</button>
      <button type="button" className="mini-button" disabled={!down} aria-label="Descer a camada" title="Descer: entra depois" onClick={() => onChange(down!)}>↓</button>
      <button type="button" className="mini-button" disabled={at < 0 || full} onClick={() => { const next = duplicateLayer(grade, chosen!); onChange(next, next.layers[at + 1].id) }}>Duplicar</button>
      <button type="button" className="mini-button" disabled={at < 0} onClick={remove}>Apagar</button>
    </div>
  </section>
}

const oldNames: Record<string, string> = { brightness: 'brilho', contrast: 'contraste', saturation: 'saturação' }
const oldText = (settings: VideoFinish) => oldColors.filter(name => settings.keys?.[name]).map(name => {
  const points = settings.keys![name]
  return `${oldNames[name]} ${points.length > 1 ? `de ${written(points[0].value)} a ${written(points[points.length - 1].value)}` : written(points[0].value)}`
}).join(', ')

function OldColors({ settings, onLeave, onClose }: { settings: VideoFinish; onLeave: () => void; onClose: () => void }) {
  return <section className="color-old">
    <h3>Este trecho usa os controles antigos</h3>
    <p>Ele tem {oldText(settings)}, feitos em «Compor e tratar imagem». Eles não andam junto com este painel: é um ou outro.</p>
    <p>O ajuste novo trabalha com a luz de outro jeito, e não existe um número que dê exatamente a mesma imagem. Por isso ele começa neutro, e os números antigos ficam à vista para você se guiar.</p>
    <p>A imagem ao lado aparece sem eles. Nada muda no trecho até você gravar.</p>
    <div className="color-row"><button type="button" className="primary" onClick={onLeave}>Passar para o ajuste novo</button>
      <button type="button" className="secondary" onClick={onClose}>Continuar com os antigos</button></div>
  </section>
}
const OldNumbers = ({ settings }: { settings: VideoFinish }) =>
  <p className="color-note">Antes: {oldText(settings)}. Saem quando você gravar a cor nova.</p>
