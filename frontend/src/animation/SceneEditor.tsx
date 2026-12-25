import { wordFrameFrom } from '@clipforge/animation'
import type { AnimationManifest, ResolvedComposition } from '@clipforge/animation'
import type { FrameFormat } from '../frameFormats'
import { asArr, asObj, describeRule, elementLayer, entryKey, findEntry, requiredBlanks } from './documentModel'
import type { Obj } from './documentModel'
import { EntryOptions, UnavailableNote } from './EntryOptions'
import PropsForm from './PropsForm'
import type { FieldContext } from './PropsForm'
import type { LayerClock } from './TrackField'

/**
 * Editor of one scene: name, timing, template choice and its generated props
 * form, or the layers of a free scene. Every edit goes through `onEdit`, which
 * applies it to a fresh parse of the editor text.
 */

type Props = {
  doc: Obj
  index: number
  /** The catalogue as the format of the document sees it (manifestForFormat). */
  manifest: AnimationManifest
  format: FrameFormat
  context: FieldContext
  onEdit: (change: (doc: Obj) => void) => void
  preview: Preview
}

/** What the Player shows, for the values that move. */
export type Preview = { composition: ResolvedComposition | null; frame: number; onSeek: (frame: number) => void }

/**
 * When a layer happens. Its length is the one written; where its scene starts, and where the words fall, only the resolved
 * composition knows.
 */
function layerClock(scene: Obj, layer: Obj, { composition, frame, onSeek }: Preview): LayerClock {
  const { startFrame, endFrame } = layer
  const known = typeof startFrame === 'number' && typeof endFrame === 'number'
  const resolved = composition?.scenes.find(item => item.id === scene.id)
  const start = known && resolved ? resolved.startFrame + startFrame : null
  return {
    timing: { durationFrames: known ? endFrame - startFrame : null, wordFrame: composition?.words && start !== null ? wordFrameFrom(composition.words, start) : null },
    start, frame, onSeek,
  }
}

function FieldIssues({ pointer, context }: { pointer: string; context: FieldContext }) {
  const issues = context.issuesAt(pointer)
  return issues.length ? <ul className="animation-field-issues">{issues.map((issue, i) =>
    <li key={i} data-severity={issue.severity}><code>{issue.code}</code> {issue.message}</li>)}</ul> : null
}

function IntegerInput({ label, value, pointer, onChange, min }: { label: string; value: unknown; pointer: string; onChange: (value: number | undefined) => void; min?: number }) {
  return <label className="animation-field">
    <span className="animation-field-label">{label}</span>
    <input type="number" step={1} min={min} value={typeof value === 'number' ? value : ''} data-pointer={pointer}
      onChange={event => onChange(event.target.value === '' ? undefined : event.target.valueAsNumber)} />
  </label>
}

export default function SceneEditor({ doc, index, manifest, format, context, onEdit, preview }: Props) {
  const scene = asObj(asArr(doc.scenes)[index])
  const base = '/scenes/' + index
  const timing = asObj(scene.timing)
  const byWords = 'wordStart' in timing || 'wordEnd' in timing
  const editScene = (change: (scene: Obj) => void) => onEdit(next => {
    const scenes = asArr(next.scenes)
    const target = asObj(scenes[index])
    change(target)
    scenes[index] = target
  })
  const setTiming = (field: string, value: number | undefined) => editScene(target => {
    const next = { ...asObj(target.timing) }
    if (value === undefined || !Number.isFinite(value)) delete next[field]
    else next[field] = value
    target.timing = next
  })

  const template = scene.kind === 'template' ? findEntry(manifest.templates, scene.template) : undefined

  return <div className="animation-scene-editor" data-pointer={base} tabIndex={-1}>
    <label className="animation-field">
      <span className="animation-field-label">Nome da cena <abbr title="obrigatório">*</abbr></span>
      <input type="text" maxLength={80} value={typeof scene.name === 'string' ? scene.name : ''} data-pointer={base + '/name'}
        onChange={event => editScene(target => { target.name = event.target.value })} />
      <span className="animation-muted">Único no documento: é por ele que você e o agente falam da cena.</span>
    </label>
    <FieldIssues pointer={base + '/name'} context={context} />

    <fieldset className="animation-fieldset" data-pointer={base + '/timing'} tabIndex={-1}>
      <legend>Tempo</legend>
      <div className="animation-segmented" role="radiogroup" aria-label="Modo de tempo">
        <label><input type="radio" checked={!byWords} onChange={() => editScene(target => { target.timing = { durationFrames: 90 } })} /> Quadros</label>
        <label><input type="radio" checked={byWords} onChange={() => editScene(target => { target.timing = { wordStart: 0, wordEnd: 0 } })} /> Palavras da narração</label>
      </div>
      {byWords
        ? <div className="animation-grid-2">
          <IntegerInput label="Primeira palavra (índice)" value={timing.wordStart} pointer={base + '/timing/wordStart'} min={0} onChange={value => setTiming('wordStart', value)} />
          <IntegerInput label="Última palavra (inclusiva)" value={timing.wordEnd} pointer={base + '/timing/wordEnd'} min={0} onChange={value => setTiming('wordEnd', value)} />
        </div>
        : <IntegerInput label="Duração em quadros (30 por segundo)" value={timing.durationFrames} pointer={base + '/timing/durationFrames'} min={1}
          onChange={value => setTiming('durationFrames', value)} />}
      {byWords && <p className="animation-muted">Exige audio.narration: os índices vêm da revisão de transcrição. O validador local não enxerga a transcrição; valide na API.</p>}
      {template && <p className="animation-muted">Regra do template: {describeRule(template.durationRule)}.</p>}
      <FieldIssues pointer={base + '/timing'} context={context} />
    </fieldset>

    {scene.kind === 'template' && <>
      <label className="animation-field">
        <span className="animation-field-label">Template</span>
        <select data-pointer={base + '/template'} value={template ? entryKey(template) : ''}
          onChange={event => {
            const entry = manifest.templates.find(item => entryKey(item) === event.target.value)
            if (!entry) return
            if (Object.keys(asObj(scene.props)).length && !window.confirm('Trocar o template recomeça as props desta cena. Continuar?')) return
            editScene(target => {
              target.template = { id: entry.id, version: entry.version }
              target.props = requiredBlanks(entry.props, context)
            })
          }}>
          {!template && <option value="">{String(asObj(scene.template).id ?? '?')}@{String(asObj(scene.template).version ?? '?')} (fora do manifesto)</option>}
          <EntryOptions entries={manifest.templates} format={format} />
        </select>
        {template && <span className="animation-muted">{template.description}</span>}
        <UnavailableNote entries={manifest.templates} format={format} one="modelo" many="modelos" />
      </label>
      <FieldIssues pointer={base + '/template'} context={context} />
      {template && <PropsForm schema={template.props} value={asObj(scene.props)} pointer={base + '/props'} context={context}
        onChange={props => editScene(target => { target.props = props })} />}
      <FieldIssues pointer={base + '/props'} context={context} />
    </>}

    {scene.kind === 'layers' && <LayersEditor scene={scene} base={base} manifest={manifest} format={format} context={context} editScene={editScene} preview={preview} />}
  </div>
}

function LayersEditor({ scene, base, manifest, format, context, editScene, preview }: { scene: Obj; base: string; manifest: AnimationManifest; format: FrameFormat; context: FieldContext; editScene: (change: (scene: Obj) => void) => void; preview: Preview }) {
  const layers = asArr(scene.layers)
  const duration = typeof asObj(scene.timing).durationFrames === 'number' ? asObj(scene.timing).durationFrames as number : 90
  const editLayer = (index: number, change: (layer: Obj) => void) => editScene(target => {
    const list = asArr(target.layers)
    const layer = asObj(list[index])
    change(layer)
    list[index] = layer
  })
  const move = (from: number, to: number) => editScene(target => {
    const list = asArr(target.layers)
    const [item] = list.splice(from, 1)
    list.splice(to, 0, item)
  })
  /** What a layerRef prop of this layer may point at, named as in the list below. */
  const siblingsOf = (index: number) => layers.flatMap((raw, i) => {
    const layer = asObj(raw)
    if (i === index || typeof layer.id !== 'string') return []
    return [{ id: layer.id, label: (i + 1) + '. ' + (findEntry(manifest.elements, layer.element)?.name ?? String(asObj(layer.element).id ?? 'elemento?')) }]
  })
  return <div className="animation-layers" data-pointer={base + '/layers'} tabIndex={-1}>
    <h3>Camadas</h3>
    <p className="animation-muted">Quadros relativos ao início da cena; o fim é exclusivo. Desenho em z crescente (empate segue a ordem da lista).</p>
    <FieldIssues pointer={base + '/layers'} context={context} />
    {layers.map((raw, index) => {
      const layer = asObj(raw)
      const pointer = base + '/layers/' + index
      const element = findEntry(manifest.elements, layer.element)
      return <details key={typeof layer.id === 'string' ? layer.id : index} className="animation-layer" open data-pointer={pointer}>
        <summary>{index + 1}. {element?.name ?? String(asObj(layer.element).id ?? 'elemento?')} <span className="animation-muted">z {String(layer.z)} · {String(layer.startFrame)}–{String(layer.endFrame)}</span></summary>
        <div className="animation-row">
          <button type="button" disabled={index === 0} onClick={() => move(index, index - 1)} aria-label={'Subir camada ' + (index + 1)}>↑</button>
          <button type="button" disabled={index === layers.length - 1} onClick={() => move(index, index + 1)} aria-label={'Descer camada ' + (index + 1)}>↓</button>
          <button type="button" disabled={layers.length <= 1} onClick={() => editScene(target => { target.layers = asArr(target.layers).filter((_, i) => i !== index) })}>Remover camada</button>
        </div>
        <label className="animation-field">
          <span className="animation-field-label">Elemento</span>
          <select data-pointer={pointer + '/element'} value={element ? entryKey(element) : ''}
            onChange={event => {
              const entry = manifest.elements.find(item => entryKey(item) === event.target.value)
              if (!entry) return
              editLayer(index, target => { target.element = { id: entry.id, version: entry.version }; target.props = requiredBlanks(entry.props, context) })
            }}>
            {!element && <option value="">(fora do manifesto)</option>}
            <EntryOptions entries={manifest.elements} format={format} />
          </select>
        </label>
        <div className="animation-grid-3">
          <IntegerInput label="Início" value={layer.startFrame} pointer={pointer + '/startFrame'} min={0} onChange={value => editLayer(index, target => { target.startFrame = value })} />
          <IntegerInput label="Fim (exclusivo)" value={layer.endFrame} pointer={pointer + '/endFrame'} min={1} onChange={value => editLayer(index, target => { target.endFrame = value })} />
          <IntegerInput label="z" value={layer.z} pointer={pointer + '/z'} onChange={value => editLayer(index, target => { target.z = value })} />
        </div>
        <FieldIssues pointer={pointer} context={context} />
        {element && <PropsForm schema={element.props} value={asObj(layer.props)} pointer={pointer + '/props'} context={{ ...context, siblingLayers: siblingsOf(index), clock: layerClock(scene, layer, preview) }}
          onChange={props => editLayer(index, target => { target.props = props })} />}
      </details>
    })}
    <label className="animation-field">
      <span className="animation-field-label">Adicionar camada</span>
      <select value="" disabled={layers.length >= 32} onChange={event => {
        const entry = manifest.elements.find(item => entryKey(item) === event.target.value)
        if (!entry) return
        const top = Math.max(0, ...layers.map(item => Number(asObj(item).z) || 0))
        editScene(target => { target.layers = [...asArr(target.layers), elementLayer(entry, duration, context, Math.min(100, top + 1))] })
      }}>
        <option value="">— escolha um elemento —</option>
        <EntryOptions entries={manifest.elements} format={format} />
      </select>
      <UnavailableNote entries={manifest.elements} format={format} one="elemento" many="elementos" />
    </label>
  </div>
}
