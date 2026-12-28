import { useEffect, useRef, useState } from 'react'
import { parseRichText } from '@clipforge/animation'
import type { ItemSchema, PropSchema, ValidationIssue } from '@clipforge/animation'
import { AnimationApiError, errorText, isAbort } from './animationApi'
import type { AnimationAsset } from './animationApi'
import { asArr, asObj, blankValue, enumValues } from './documentModel'
import type { BlankContext, Obj } from './documentModel'
import { describeAsset, refusalReasons } from './playerAssets'
import type { RefusalReason } from './playerAssets'
import TrackField from './TrackField'
import PathField from './PathField'
import { layerFrame } from './layerClock'
import type { LayerClock } from './layerClock'
import { movementFrom } from './trackPoints'

/**
 * Props form generated from the manifest schema of a template or element.
 * Each control carries `data-pointer` (the JSON Pointer of its value in the
 * document) so clicking a validation issue can focus it.
 *
 * Absence matters in the contract: an optional prop that is absent takes its
 * manifest default; `null` is never absence. Clearing an optional control
 * removes the key instead of writing an empty or null value.
 */

export type FieldContext = BlankContext & {
  brandColors: Record<string, string>
  issuesAt: (pointer: string) => ValidationIssue[]
  /** Everything inside the value at `pointer`, for a field that shows it whole. */
  issuesUnder: (pointer: string) => ValidationIssue[]
  /** The other layers of the scene being edited, for layerRef props (LayersEditor); absent elsewhere. */
  siblingLayers?: { id: string; label: string }[]
  /** The project's asset store (F5); absent where no project is known (the asset field is then a plain UUID input). */
  assets?: AssetFieldContext
  /** When the values of the layer being edited happen (LayersEditor); absent outside a layer. */
  clock?: LayerClock
  undo?: { can: boolean; run: () => void }
}

export type AssetFieldContext = {
  /** null while the list loads. */
  list: AnimationAsset[] | null
  error: string
  /** Imports a file into the project's store; resolves to the asset (an existing one when the bytes are already there). */
  importFile: (file: File, onProgress: (fraction: number) => void, signal: AbortSignal) => Promise<AnimationAsset>
}

/** Extensions the API accepts per kind (AnimationAssetStore); only a hint for the file picker, the API decides. */
const ASSET_EXTENSIONS: Record<string, string[]> = {
  image: ['.jpg', '.jpeg', '.png', '.webp'],
  video: ['.mp4', '.mov', '.m4v', '.webm', '.mkv'],
  audio: ['.wav', '.mp3', '.m4a', '.flac', '.ogg'],
  lottie: ['.json'],
}

/**
 * The asset prop: a select of the project's assets of the accepted kinds and a minimal import (file → POST, with
 * progress and failure visible). The value stays the asset id; the validators check it against the same store.
 */
function AssetControl({ kinds, value, pointer, required, label, onChange, context, invalid }:
  { kinds: string[]; value: unknown; pointer: string; required: boolean; label: string; onChange: (value: unknown) => void; context: FieldContext; invalid: boolean }) {
  const store = context.assets
  const [upload, setUpload] = useState<{ name: string; fraction: number } | null>(null)
  const [uploadError, setUploadError] = useState<{ text: string; reasons: RefusalReason[] } | null>(null)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  const text = typeof value === 'string' ? value : ''
  if (!store) {
    return <div className="animation-text">
      <input aria-label={label} data-pointer={pointer} aria-invalid={invalid} type="text" value={text} placeholder="UUID do asset"
        onChange={event => onChange(event.target.value === '' && !required ? undefined : event.target.value)} />
      <span className="animation-muted">Tipos aceitos: {kinds.join(', ')}.</span>
    </div>
  }
  const options = (store.list ?? []).filter(asset => kinds.includes(asset.kind))
  const known = options.some(asset => asset.assetId === text.toLowerCase())

  async function importFile(file: File) {
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setUploadError(null)
    setUpload({ name: file.name, fraction: 0 })
    try {
      const asset = await store!.importFile(file, fraction => setUpload({ name: file.name, fraction }), current.signal)
      if (!kinds.includes(asset.kind)) setUploadError({ text: 'Importado como ' + asset.kind + ', mas este campo aceita ' + kinds.join(', ') + '.', reasons: [] })
      else onChange(asset.assetId)
    } catch (err) {
      if (!isAbort(err)) setUploadError({ text: errorText(err), reasons: err instanceof AnimationApiError ? refusalReasons(err.issues, errorText(err)) : [] })
    } finally {
      if (controller.current === current) { controller.current = null; setUpload(null) }
    }
  }

  return <div className="animation-text">
    <select aria-label={label} data-pointer={pointer} aria-invalid={invalid} value={known ? text.toLowerCase() : text}
      onChange={event => onChange(event.target.value === '' && !required ? undefined : event.target.value)}>
      <option value="">{store.list === null ? 'Carregando os assets…' : options.length ? '— escolha um asset —' : '(nenhum asset deste tipo: importe um arquivo)'}</option>
      {text !== '' && !known && <option value={text}>{text} (não está no projeto)</option>}
      {options.map(asset => <option key={asset.assetId} value={asset.assetId}>{describeAsset(asset)}</option>)}
    </select>
    <label className="animation-inline">
      Importar arquivo
      <input type="file" disabled={upload !== null} accept={kinds.flatMap(kind => ASSET_EXTENSIONS[kind] ?? []).join(',')}
        onChange={event => {
          const file = event.target.files?.[0]
          event.target.value = ''
          if (file) void importFile(file)
        }} />
    </label>
    {upload && <span role="status" className="animation-muted">
      Enviando {upload.name}: {Math.round(upload.fraction * 100)}%
      {' '}<button type="button" className="animation-link" onClick={() => controller.current?.abort()}>Cancelar</button>
    </span>}
    {uploadError && <div role="alert">
      <span className="animation-error">{uploadError.text}</span>
      {uploadError.reasons.length > 0 && <ul className="animation-field-issues">
        {uploadError.reasons.map(reason => <li key={reason.path + reason.message}>
          {reason.path && <code>{reason.path}</code>} {reason.message}{reason.hint && ' — ' + reason.hint}
        </li>)}
      </ul>}
    </div>}
    {store.error && <span role="alert" className="animation-error">Assets do projeto: {store.error}</span>}
    <span className="animation-muted">Tipos aceitos: {kinds.join(', ')}. O arquivo fica no store do projeto; o documento guarda só o id.</span>
  </div>
}

const HEX = /^#[0-9a-fA-F]{6}$/

const codePoints = (value: string) => Array.from(value).length

/** The empty choice of a list; some elements choose by themselves and the manifest has no value to show. */
const defaultOption = (value: unknown) => value === undefined ? '(padrão do elemento)' : '(padrão: ' + describeDefault(value) + ')'

function describeDefault(value: unknown) {
  if (value === undefined) return ''
  if (typeof value === 'boolean') return value ? 'sim' : 'não'
  return typeof value === 'string' ? value : JSON.stringify(value)
}

function Issues({ pointer, context, inside = false }: { pointer: string; context: FieldContext; inside?: boolean }) {
  const issues = inside ? context.issuesUnder(pointer) : context.issuesAt(pointer)
  if (issues.length === 0) return null
  return <ul className="animation-field-issues">{issues.map((issue, index) =>
    <li key={index} data-severity={issue.severity}><code>{issue.code}</code> {issue.message}</li>)}</ul>
}

type ValueProps = {
  schema: ItemSchema
  value: unknown
  pointer: string
  required: boolean
  fallback?: unknown
  label: string
  onChange: (value: unknown) => void
  context: FieldContext
  /** The props around this one, for a field that also changes another: `along` is the value that walks along a path. */
  beside?: { props: Obj; change: (props: Obj) => void; along: string | undefined }
}

function ColorControl({ value, pointer, required, fallback, label, onChange, context, invalid }: Omit<ValueProps, 'schema'> & { invalid: boolean }) {
  const tokens = Object.keys(context.brandColors)
  const text = typeof value === 'string' ? value : ''
  const isHex = HEX.test(text)
  const resolved = isHex ? text : context.brandColors[text || String(fallback ?? '')]
  const mode = value === undefined ? '' : isHex ? '#hex' : text
  return <div className="animation-color">
    <span className="animation-swatch" style={{ background: resolved ?? 'transparent' }} aria-hidden="true" />
    <select aria-label={label} data-pointer={pointer} aria-invalid={invalid} value={tokens.includes(mode) || mode === '' || mode === '#hex' ? mode : '?'}
      onChange={event => {
        const next = event.target.value
        if (next === '') onChange(undefined)
        else if (next === '#hex') onChange(isHex ? text : (resolved ?? '#FFFFFF').toUpperCase())
        else onChange(next)
      }}>
      {!required && <option value="">{defaultOption(fallback)}</option>}
      {required && value === undefined && <option value="">— escolha —</option>}
      {!tokens.includes(mode) && mode !== '' && mode !== '#hex' && <option value="?">{text} (fora da marca)</option>}
      {tokens.map(token => <option key={token} value={token}>{token} · {context.brandColors[token]}</option>)}
      <option value="#hex">Hex personalizado…</option>
    </select>
    {isHex && <>
      <input type="color" aria-label={label + ' (seletor)'} value={text.toLowerCase()} onChange={event => onChange(event.target.value.toUpperCase())} />
      <input type="text" aria-label={label + ' (hex)'} value={text} maxLength={7} onChange={event => onChange(event.target.value)} />
    </>}
  </div>
}

function ListControl({ schema, value, pointer, label, onChange, context }: ValueProps & { schema: Extract<ItemSchema, { type: 'list' }> }) {
  const items = asArr(value)
  const move = (from: number, to: number) => {
    const next = [...items]
    const [item] = next.splice(from, 1)
    next.splice(to, 0, item)
    onChange(next)
  }
  return <div className="animation-list" data-pointer={pointer} tabIndex={-1}>
    <p className="animation-muted">{items.length} de {schema.min}–{schema.max} itens</p>
    {items.map((item, index) => <fieldset key={index} className="animation-list-item">
      <legend>{label} {index + 1}</legend>
      <div className="animation-row">
        <button type="button" disabled={index === 0} onClick={() => move(index, index - 1)} aria-label={'Subir item ' + (index + 1)}>↑</button>
        <button type="button" disabled={index === items.length - 1} onClick={() => move(index, index + 1)} aria-label={'Descer item ' + (index + 1)}>↓</button>
        <button type="button" disabled={items.length <= schema.min} onClick={() => onChange(items.filter((_, i) => i !== index))}>Remover</button>
      </div>
      <ValueControl schema={schema.of} value={item} pointer={pointer + '/' + index} required label={label + ' ' + (index + 1)}
        onChange={next => onChange(items.map((old, i) => (i === index ? next : old)))} context={context} />
    </fieldset>)}
    <button type="button" disabled={items.length >= schema.max} onClick={() => onChange([...items, blankValue(schema.of, context)])}>Adicionar item</button>
  </div>
}

function ValueControl(props: ValueProps) {
  const { schema, value, pointer, required, fallback, label, onChange, context } = props
  const invalid = context.issuesAt(pointer).some(issue => issue.severity === 'error')
  const common = { 'aria-label': label, 'data-pointer': pointer, 'aria-invalid': invalid }
  const clear = (next: unknown) => onChange(next === '' && !required ? undefined : next)

  switch (schema.type) {
    case 'text':
    case 'richText': {
      const text = typeof value === 'string' ? value : ''
      const rich = schema.type === 'richText' ? parseRichText(text) : null
      // Limits count the visible text only (markers excluded), as the validator does.
      const visible = rich?.ok ? rich.visible : text
      return <div className="animation-text">
        {schema.maxLines > 1
          ? <textarea {...common} rows={Math.min(schema.maxLines, 4)} value={text} placeholder={describeDefault(fallback)} onChange={event => clear(event.target.value)} />
          : <input {...common} type="text" value={text} placeholder={describeDefault(fallback)} onChange={event => clear(event.target.value)} />}
        <span className="animation-muted">
          {codePoints(visible)}/{schema.maxChars} caracteres · até {schema.maxLines} {schema.maxLines === 1 ? 'linha' : 'linhas'}
          {rich && <> · palavras-chave com [[palavra]]{rich.ok ? ' (' + rich.keywords + ')' : <> · <strong>{rich.reason}</strong></>}</>}
        </span>
      </div>
    }
    case 'number':
    case 'integer':
      return <div className="animation-row">
        <input {...common} type="number" min={schema.min} max={schema.max} step={schema.type === 'integer' ? 1 : 'any'}
          value={typeof value === 'number' ? value : ''} placeholder={describeDefault(fallback)}
          onChange={event => {
            if (event.target.value === '') onChange(undefined)
            else if (Number.isFinite(event.target.valueAsNumber)) onChange(event.target.valueAsNumber)
          }} />
        <span className="animation-muted">{schema.min} a {schema.max}{schema.type === 'integer' ? ', inteiro' : ''}</span>
      </div>
    case 'boolean':
      return <select {...common} value={value === true ? 'true' : value === false ? 'false' : ''}
        onChange={event => onChange(event.target.value === '' ? undefined : event.target.value === 'true')}>
        {(!required || value === undefined) && <option value="">{required ? '— escolha —' : defaultOption(fallback)}</option>}
        <option value="true">Sim</option>
        <option value="false">Não</option>
      </select>
    case 'enum': {
      const options = enumValues(schema, context)
      return <select {...common} value={typeof value === 'string' ? value : ''} onChange={event => onChange(event.target.value === '' ? undefined : event.target.value)}>
        {(!required || value === undefined) && <option value="">{required ? '— escolha —' : defaultOption(fallback)}</option>}
        {typeof value === 'string' && !options.includes(value) && <option value={value}>{value} ({schema.values.includes(value) ? 'de outra marca' : 'inválido'})</option>}
        {options.map(option => <option key={option} value={option}>{option}</option>)}
      </select>
    }
    case 'color':
      return <ColorControl {...props} invalid={invalid} />
    case 'asset':
      return <AssetControl kinds={schema.kinds} value={value} pointer={pointer} required={required} label={label} onChange={onChange}
        context={context} invalid={invalid} />
    case 'dataRef':
      return <select {...common} value={typeof value === 'string' ? value : ''} onChange={event => onChange(event.target.value === '' ? undefined : event.target.value)}>
        <option value="">{context.dataIds.length ? '— escolha uma série —' : '(nenhuma série: crie na aba Dados)'}</option>
        {typeof value === 'string' && value !== '' && !context.dataIds.includes(value) && <option value={value}>{value} (não existe)</option>}
        {context.dataIds.map(id => <option key={id} value={id}>{id}</option>)}
      </select>
    case 'layerRef': {
      const layers = context.siblingLayers ?? []
      // The runtime and the validator compare layer ids without case.
      const current = typeof value === 'string' ? layers.find(layer => layer.id.toLowerCase() === value.toLowerCase())?.id ?? value : ''
      return <select {...common} value={current} onChange={event => onChange(event.target.value === '' ? undefined : event.target.value)}>
        <option value="">{layers.length ? '— escolha uma camada —' : '(nenhuma outra camada nesta cena)'}</option>
        {current !== '' && !layers.some(layer => layer.id === current) && <option value={current}>{current} (não está na cena)</option>}
        {layers.map(layer => <option key={layer.id} value={layer.id}>{layer.label}</option>)}
      </select>
    }
    case 'path': {
      const path = asObj(value)
      if (context.clock?.sheet && props.beside && value !== undefined) {
        const { props: all, change } = props.beside
        return <PathField name={pointer.slice(pointer.lastIndexOf('/') + 1)} props={all} along={props.beside.along} pointer={pointer} label={label} clock={context.clock} sheet={context.clock.sheet} undo={context.undo} onChange={change} />
      }
      return <span className="animation-muted" data-pointer={pointer} tabIndex={-1}>{value === undefined ? 'Sem caminho.' : `Caminho${path.closed === true ? ' fechado' : ''} de ${asArr(path.nodes).length} nós, escrito no documento.`}</span>
    }
    case 'pattern': {
      const rule = asObj(value)
      return <span className="animation-muted" data-pointer={pointer} tabIndex={-1}>{value === undefined ? 'Sem regra.' : `Regra de ${String(rule.count)} cópias, semente ${String(rule.seed)}, escrita no documento.`}</span>
    }
    case 'track': {
      const track = asObj(value)
      // What a movement is exchanged for: the value it starts from, or the one it wobbles around.
      const fixed = 'points' in track ? asObj(asArr(track.points)[0]).value : track.value
      // The number field is only for a fixed value: typed over points, a wobble or a link it would silently throw the movement away.
      if ('points' in track || 'wobble' in track || 'link' in track) return <>
        <TrackField value={track} schema={schema} pointer={pointer} label={label} clock={context.clock} undo={context.undo} onChange={onChange}
          onFix={() => onChange(typeof fixed === 'number' ? { value: fixed } : blankValue(schema, context))} />
        <Issues pointer={pointer} context={context} inside />
      </>
      const starting = typeof track.value === 'number' ? track.value : value === undefined ? asObj(fallback).value : undefined
      return <div className="animation-row">
        <input {...common} type="number" min={schema.min} max={schema.max} step="any" value={typeof track.value === 'number' ? track.value : ''}
          placeholder={describeDefault(fallback === undefined ? undefined : asObj(fallback).value)}
          onChange={event => {
            if (event.target.value === '') onChange(undefined)
            else if (Number.isFinite(event.target.valueAsNumber)) onChange({ value: event.target.valueAsNumber })
          }} />
        <span className="animation-muted">{schema.min} a {schema.max}, valor fixo</span>
        {typeof starting === 'number' && <button type="button" onClick={() => onChange(movementFrom(track, starting, layerFrame(context.clock) ?? 0))}>Fazer se mover</button>}
      </div>
    }
    case 'list':
      return <ListControl {...props} schema={schema} />
    case 'object':
      return <fieldset className="animation-object" data-pointer={pointer} tabIndex={-1}>
        <legend>{label}</legend>
        <PropsForm schema={schema.fields} value={asObj(value)} pointer={pointer} context={context} onChange={onChange} />
      </fieldset>
  }
}

type FormProps = {
  schema: Record<string, PropSchema>
  value: Obj
  pointer: string
  onChange: (next: Obj) => void
  context: FieldContext
}

export default function PropsForm({ schema, value, pointer, onChange, context }: FormProps) {
  const unknown = Object.keys(value).filter(name => !(name in schema))
  const set = (name: string, next: unknown) => {
    const copy = { ...value }
    if (next === undefined) delete copy[name]
    else copy[name] = next
    onChange(copy)
  }
  return <div className="animation-props">
    {Object.entries(schema).map(([name, prop]) => {
      const fieldPointer = pointer + '/' + name
      const label = prop.label ?? name
      const present = name in value
      return <div className="animation-field" key={name}>
        <div className="animation-field-head">
          <span className="animation-field-label">{label}{prop.required && <abbr title="obrigatória"> *</abbr>}</span>
          <code className="animation-muted">{name} · {prop.type}</code>
          {!prop.required && present && <button type="button" className="animation-link" onClick={() => set(name, undefined)}>usar padrão</button>}
        </div>
        {prop.description && <p className="animation-muted">{prop.description}</p>}
        <ValueControl schema={prop} value={value[name]} pointer={fieldPointer} required={prop.required} fallback={prop.default}
          label={label} onChange={next => set(name, next)} context={context}
          beside={{ props: value, change: onChange, along: Object.keys(schema).find(key => { const track = schema[key]; return track.type === 'track' && track.along === name }) }} />
        <Issues pointer={fieldPointer} context={context} inside={prop.type === 'path'} />
      </div>
    })}
    {unknown.map(name => <div className="animation-field" key={name}>
      <div className="animation-field-head">
        <span className="animation-field-label">{name}</span>
        <code className="animation-muted">fora do manifesto</code>
        <button type="button" className="animation-link" onClick={() => set(name, undefined)}>remover</button>
      </div>
      <code className="animation-muted" data-pointer={pointer + '/' + name} tabIndex={-1}>{JSON.stringify(value[name])}</code>
      <Issues pointer={pointer + '/' + name} context={context} />
    </div>)}
  </div>
}
