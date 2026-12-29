import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, ReactNode } from 'react'
import JobWaitReason from '../shared/JobWaitReason'
import { API, json, request } from './api'
import { FONT_FAMILIES, FPS, transformAt } from '../../../carousel/canvas.mjs'
import MotionAudio from './MotionAudio'
import MotionPreview from './MotionPreview'
import MotionScenes from './MotionScenes'
import NumberField from './NumberField'
import { FRAME_FORMATS, arrangeScenes, formatOf, newLayer, upgradeComposition, withFormat } from './defaults'
import type { FrameFormat } from './defaults'
import type { Align, Asset, AudioTrack, Card, Easing, FontFamily, Job, Key, Layer, Scene, Workspace } from './types'

const CLIP_LIMIT = 900
const LAYER_LIMIT = 24
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
const timeLabel = (frame: number) => (frame / FPS).toFixed(2).replace('.', ',') + ' s'
const ORIGIN = API.replace(/\/api$/, '')
// The anchor is the fixed point of scale; x/y keep placing the unscaled top-left corner.
const ANCHORS = [
  ['0,0', 'Canto superior esquerdo'], ['0.5,0', 'Topo, centro'], ['1,0', 'Canto superior direito'],
  ['0,0.5', 'Meio, esquerda'], ['0.5,0.5', 'Centro'], ['1,0.5', 'Meio, direita'],
  ['0,1', 'Canto inferior esquerdo'], ['0.5,1', 'Base, centro'], ['1,1', 'Canto inferior direito'],
]
const WEIGHTS = [400, 500, 600, 700, 800, 900]
// The color picker only knows #rrggbb. An alpha byte set through the API survives a change of hue.
const opaque = (color: string) => color.slice(0, 7)
const keepAlpha = (picked: string, current: string) => picked + current.slice(7)

function sceneOffset(scenes: Scene[], id: string) {
  let start = 0
  for (const scene of scenes) {
    if (scene.id === id) break
    start += scene.durationFrames
  }
  return start
}

export default function MotionEditor({ initial }: { initial: Workspace }) {
  const [workspace, setWorkspace] = useState(initial)
  const [composition, setComposition] = useState(initial.document)
  const [sceneId, setSceneId] = useState(initial.document.scenes?.[0].id)
  const [selectedId, setSelectedId] = useState((initial.document.scenes?.[0].layers ?? initial.document.layers).at(-1)?.id)
  const [frame, setFrame] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [jobId, setJobId] = useState(initial.renderJobId)
  const [loadedCards, setCards] = useState<{ jobId: string; items: Card[] }>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const playbackStart = useRef(0)
  const projectPath = '/motion/projects/' + workspace.project.id
  const scenes = composition.scenes ?? []
  const scene = scenes.find(item => item.id === sceneId) ?? scenes[0]
  const offset = scene ? sceneOffset(scenes, scene.id) : 0
  const layers = scene?.layers ?? composition.layers
  const sceneDuration = scene?.durationFrames ?? composition.durationFrames
  const selected = layers.find(layer => layer.id === selectedId)
  const dirty = composition !== workspace.document
  const relative = selected ? clamp(frame - offset - selected.startFrame, 0, selected.endFrame - selected.startFrame - 1) : 0
  const position = selected ? transformAt(selected.keys, relative) : undefined
  const key = selected?.keys.find(item => item.frame === relative)
  const activeJob = job?.id === jobId && (job?.status === 'queued' || job?.status === 'running')

  useEffect(() => {
    if (!playing) return
    let requestId = 0
    const start = performance.now()
    const step = (now: number) => {
      const next = Math.min(composition.durationFrames - 1, playbackStart.current + Math.floor((now - start) * FPS / 1000))
      setFrame(next)
      if (next < composition.durationFrames - 1) requestId = requestAnimationFrame(step)
      else setPlaying(false)
    }
    requestId = requestAnimationFrame(step)
    return () => cancelAnimationFrame(requestId)
  }, [composition.durationFrames, playing])

  useEffect(() => {
    if (!jobId) return
    const controller = new AbortController()
    let timer = 0
    const poll = async () => {
      try {
        const result = await request<Job>('/jobs/' + jobId, { signal: controller.signal })
        if (controller.signal.aborted) return
        setJob(result)
        if (result.status === 'queued' || result.status === 'running') timer = window.setTimeout(poll, 750)
      } catch (err) {
        if (!controller.signal.aborted) setError((err as Error).message)
      }
    }
    void poll()
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [jobId])

  const completedId = job?.id === jobId && job?.status === 'completed' ? job.id : undefined
  useEffect(() => {
    if (!completedId) return
    const controller = new AbortController()
    // v1 documents and exports made before cards existed answer 404: the single MP4 stays available.
    void request<Card[]>('/motion/renders/' + completedId + '/cards', { signal: controller.signal })
      .then(items => setCards({ jobId: completedId, items })).catch(() => {})
    return () => controller.abort()
  }, [completedId])
  const cards = loadedCards && loadedCards.jobId === completedId ? loadedCards.items : []

  function togglePlay() {
    const start = frame === composition.durationFrames - 1 ? 0 : frame
    playbackStart.current = start
    if (!playing) setFrame(start)
    setPlaying(value => !value)
  }

  function selectScene(id: string) {
    const next = scenes.find(item => item.id === id)
    if (!next) return
    setSceneId(id)
    setSelectedId(next.layers.at(-1)?.id)
    setPlaying(false)
    setFrame(sceneOffset(scenes, id))
  }

  function changeScenes(next: Scene[], id: string) {
    if (composition.version !== 2) return
    const nextScene = next.find(item => item.id === id)
    if (!nextScene) return
    setComposition(arrangeScenes(composition, next))
    setSceneId(id)
    if (id !== scene?.id) setSelectedId(nextScene.layers.at(-1)?.id)
    setPlaying(false)
    const localFrame = id === scene?.id ? clamp(frame - offset, 0, nextScene.durationFrames - 1) : 0
    setFrame(sceneOffset(next, id) + localFrame)
  }

  function upgrade() {
    const document = upgradeComposition(composition)
    setComposition(document)
    setSceneId(document.scenes[0].id)
    setPlaying(false)
  }

  function select(layer: Layer) {
    setSelectedId(layer.id)
    setPlaying(false)
    if (frame < offset + layer.startFrame || frame >= offset + layer.endFrame) setFrame(offset + layer.startFrame)
  }

  function updateLayers(change: (current: Layer[]) => Layer[]) {
    setComposition(value => value.version === 1 ? { ...value, layers: change(value.layers) } : {
      ...value, scenes: value.scenes.map(item => item.id === scene?.id ? { ...item, layers: change(item.layers) } : item),
    })
  }

  function updateLayer(update: Partial<Layer>) {
    updateLayers(current => current.map(layer => layer.id === selectedId ? { ...layer, ...update } : layer))
  }

  function updateKey(update: Partial<Key>) {
    if (!selected || !position) return
    if (!key && selected.keys.length >= 32) { setError('A camada atingiu o limite de 32 quadros-chave.'); return }
    const next = { ...position, frame: relative, easing: key?.easing ?? 'linear', ...update }
    updateLayer({ keys: [...selected.keys.filter(item => item.frame !== relative), next].sort((a, b) => a.frame - b.frame) })
    setPlaying(false)
    if (frame < offset + selected.startFrame || frame >= offset + selected.endFrame) setFrame(offset + selected.startFrame + relative)
  }

  function addLayer(kind: Layer['kind'], asset?: Asset) {
    const layer = newLayer(kind, sceneDuration, asset)
    updateLayers(current => [...current, layer])
    select(layer)
  }

  function reorder(step: number) {
    const next = [...layers]
    const index = next.findIndex(layer => layer.id === selectedId)
    if (index < 0 || !next[index + step]) return
    const [layer] = next.splice(index, 1)
    next.splice(index + step, 0, layer)
    updateLayers(() => next)
  }

  function removeLayer() {
    const next = layers.filter(layer => layer.id !== selectedId)
    updateLayers(() => next)
    setSelectedId(next.at(-1)?.id)
  }

  function changeAudio(audio?: AudioTrack) {
    setComposition(value => value.version === 2 ? { ...value, audio } : value)
    setPlaying(false)
  }

  function attachAudio(asset?: Asset) {
    changeAudio(asset ? {
      assetId: asset.id, startFrame: 0, endFrame: Math.min(composition.durationFrames, asset.durationFrames),
      sourceStartFrame: 0, volume: 0.8, fadeInFrames: 0, fadeOutFrames: 0,
    } : undefined)
  }

  async function handleUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0]
    event.currentTarget.value = ''
    if (!file) return
    const data = new FormData()
    data.append('file', file)
    setBusy(true); setError('')
    try {
      const asset = await request<Asset>(projectPath + '/assets', { method: 'POST', body: data })
      setWorkspace(value => ({ ...value, assets: [...value.assets, asset] }))
      if (asset.kind === 'audio') attachAudio(asset)
      else addLayer(asset.kind, asset)
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }

  async function save(render: boolean) {
    setBusy(true); setPlaying(false); setError('')
    try {
      let current = workspace
      if (dirty) {
        current = await request<Workspace>(projectPath, json('PUT', { expectedRevisionId: workspace.project.revisionId, document: composition }))
        setWorkspace(current); setComposition(current.document); setJobId(undefined); setJob(null)
      }
      if (render) {
        const queued = await request<Job>(projectPath + '/revisions/' + current.project.revisionId + '/render', { method: 'POST' })
        setJob(queued); setJobId(queued.id)
      }
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }

  async function cancel() {
    if (!jobId) return
    try { setJob(await request<Job>('/jobs/' + jobId + '/cancel', { method: 'POST' })) }
    catch (err) { setError((err as Error).message) }
  }

  const source = workspace.assets.find(asset => asset.id === selected?.assetId)
  const minDuration = Math.max(1, ...layers.map(layer => layer.endFrame))
  const limit = layers.length >= LAYER_LIMIT || busy
  let inspector: ReactNode = null
  if (selected && position) {
    const typed = selected.kind === 'text' || selected.kind === 'pill'
    const anchor = (selected.anchorX ?? 0) + ',' + (selected.anchorY ?? 0)
    const span = selected.endFrame - selected.startFrame
    const lastKey = selected.keys.at(-1)?.frame ?? 0
    const endLimit = selected.kind === 'video' && source
      ? Math.min(sceneDuration, selected.startFrame + source.durationFrames - selected.sourceStartFrame)
      : sceneDuration
    inspector = <div className="motion-inspector" aria-label="Inspetor da camada">
      <h2>Camada</h2>
      <label>Nome<input value={selected.name} maxLength={80} onChange={event => updateLayer({ name: event.target.value })} /></label>
      <div className="motion-fields">
        <NumberField label="Entrada (quadro)" value={selected.startFrame} min={0} max={sceneDuration - span}
          onChange={startFrame => updateLayer({ startFrame, endFrame: startFrame + span })} />
        <NumberField label="Saída (quadro)" value={selected.endFrame} min={selected.startFrame + lastKey + 1} max={endLimit}
          onChange={endFrame => updateLayer({ endFrame })} />
        <NumberField label="Largura" value={selected.width} min={1} max={2160} onChange={width => updateLayer({ width })} />
        <NumberField label="Altura" value={selected.height} min={1} max={3840} onChange={height => updateLayer({ height })} />
        {selected.kind !== 'text' && <NumberField label="Cantos" value={selected.radius} min={0} max={540} onChange={radius => updateLayer({ radius })} />}
        {typed && <NumberField label="Tamanho da fonte" value={selected.fontSize} min={8} max={400} onChange={fontSize => updateLayer({ fontSize })} />}
        {(typed || selected.kind === 'shape') && <label>{selected.kind === 'pill' ? 'Fundo' : 'Cor'}<input type="color" value={opaque(selected.fill)} onChange={event => updateLayer({ fill: keepAlpha(event.target.value, selected.fill) })} /></label>}
        {selected.kind === 'pill' && <label>Cor do texto<input type="color" value={opaque(selected.color ?? '#ffffff')} onChange={event => updateLayer({ color: keepAlpha(event.target.value, selected.color ?? '#ffffff') })} /></label>}
        {selected.kind === 'pill' && <NumberField label="Margem lateral" value={selected.padding ?? Math.round(selected.fontSize * 0.6)} min={0} max={400}
          onChange={padding => updateLayer({ padding })} />}
        {selected.kind === 'video' && source && <NumberField label="Início no vídeo" value={selected.sourceStartFrame} min={0}
          max={source.durationFrames - span} onChange={sourceStartFrame => updateLayer({ sourceStartFrame })} />}
      </div>
      {typed && <label>Texto<textarea maxLength={500} rows={3} value={selected.text ?? ''} onChange={event => updateLayer({ text: event.target.value })} /></label>}
      {typed && <div className="motion-fields">
        <label>Fonte<select value={selected.fontFamily ?? 'Arial'}
          onChange={event => updateLayer({ fontFamily: event.target.value === 'Arial' ? undefined : event.target.value as FontFamily })}>
          {FONT_FAMILIES.map(family => <option key={family} value={family}>{family}</option>)}
        </select></label>
        <label>Peso<select value={selected.fontWeight ?? 700}
          onChange={event => updateLayer({ fontWeight: Number(event.target.value) === 700 ? undefined : Number(event.target.value) })}>
          {WEIGHTS.map(weight => <option key={weight} value={weight}>{weight}</option>)}
        </select></label>
        <label>Alinhamento<select value={selected.align ?? 'left'}
          onChange={event => updateLayer({ align: event.target.value === 'left' ? undefined : event.target.value as Align })}>
          <option value="left">Esquerda</option><option value="center">Centro</option><option value="right">Direita</option>
        </select></label>
      </div>}
      <label>Âncora da escala<select value={anchor}
        onChange={event => {
          const [anchorX, anchorY] = event.target.value.split(',').map(Number)
          updateLayer(anchorX === 0 && anchorY === 0 ? { anchorX: undefined, anchorY: undefined } : { anchorX, anchorY })
        }}>
        {!ANCHORS.some(([value]) => value === anchor) && <option value={anchor}>Personalizada ({anchor})</option>}
        {ANCHORS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <h2>Quadros-chave</h2>
      <div className="motion-keys">{selected.keys.map(item => <button type="button" key={item.frame} aria-pressed={item.frame === relative}
        onClick={() => { setPlaying(false); setFrame(offset + selected.startFrame + item.frame) }}>{selected.startFrame + item.frame}</button>)}</div>
      <div className="motion-fields">
        <NumberField label="Posição X" value={Math.round(position.x)} min={-2160} max={3240} onChange={x => updateKey({ x })} />
        <NumberField label="Posição Y" value={Math.round(position.y)} min={-3840} max={5760} onChange={y => updateKey({ y })} />
        <NumberField label="Escala" value={Number(position.scale.toFixed(2))} min={0.05} max={4} step={0.01} onChange={scale => updateKey({ scale })} />
        <NumberField label="Opacidade" value={Number(position.opacity.toFixed(2))} min={0} max={1} step={0.01} onChange={opacity => updateKey({ opacity })} />
      </div>
      <label>Interpolação<select value={key?.easing ?? 'linear'} onChange={event => updateKey({ easing: event.target.value as Easing })}>
        <option value="linear">Linear</option><option value="ease-out">Desaceleração</option><option value="ease-in-out">Aceleração e desaceleração</option>
      </select></label>
      <div className="motion-actions">
        <button type="button" disabled={!!key} onClick={() => updateKey({})}>Adicionar quadro</button>
        <button type="button" disabled={!key || key.frame === 0} onClick={() => updateLayer({ keys: selected.keys.filter(item => item !== key) })}>Remover quadro</button>
      </div>
    </div>
  }

  return <>
    <header className="motion-project-head">
      <h1>{workspace.project.name}</h1>
      <div className="motion-actions">
        <button disabled={busy || !dirty} onClick={() => void save(false)}>Salvar</button>
        <button className="motion-primary" disabled={busy || activeJob} onClick={() => void save(true)}>Exportar MP4</button>
      </div>
    </header>
    {error && <p className="motion-error" role="alert">{error}</p>}
    {job && job.id === jobId && <div className="motion-job" role="status">
      {job.status === 'completed' && <><span>MP4 pronto{dirty && ' da revisão salva'}</span><a href={API + '/motion/renders/' + job.id}>Salvar MP4</a>
        {cards.length > 0 && <span className="motion-cards">Cards do carrossel:{cards.map(card =>
          <a key={card.index} href={ORIGIN + card.video} title={card.name + ' (' + timeLabel(card.durationFrames) + ')'}>{card.index}</a>)}</span>}</>}
      {activeJob && <><span>{job.status === 'queued' ? 'Na fila' : 'Renderizando'}</span><JobWaitReason jobId={job.id} status={job.status} /><progress max={100} value={job.progress} /><button onClick={() => void cancel()}>Cancelar</button></>}
      {job.status === 'failed' && <span>{job.errorMessage ?? 'O render falhou.'}</span>}
      {job.status === 'cancelled' && <span>Render cancelado.</span>}
    </div>}
    <fieldset className="motion-editor-fields" disabled={busy}>
    {composition.version === 2 && scene ? <MotionScenes document={composition} scene={scene} select={selectScene} onChange={changeScenes} />
      : <p className="motion-legacy"><button type="button" onClick={upgrade}>Organizar em cenas e adicionar áudio</button></p>}
    <div className="motion-workspace">
      <section className="motion-layers">
        <h2>Camadas</h2>
        <div className="motion-actions">
          <button disabled={limit} onClick={() => addLayer('text')}>Texto</button>
          <button disabled={limit} onClick={() => addLayer('pill')}>Pílula</button>
          <button disabled={limit} onClick={() => addLayer('shape')}>Forma</button>
          <label className="motion-upload">Imagem, SVG ou vídeo<input type="file" accept="image/png,image/jpeg,image/svg+xml,.svg,video/mp4" disabled={limit} onChange={event => void handleUpload(event)} /></label>
        </div>
        {workspace.assets.some(asset => asset.kind !== 'audio') && <label>Arquivos do projeto<select value="" disabled={limit} onChange={event => {
          const asset = workspace.assets.find(item => item.id === event.target.value)
          if (asset && asset.kind !== 'audio') addLayer(asset.kind, asset)
        }}><option value="">Adicionar arquivo existente</option>{workspace.assets.filter(asset => asset.kind !== 'audio').map(asset => <option key={asset.id} value={asset.id}>{asset.name}</option>)}</select></label>}
        <div className="motion-layer-list">{[...layers].reverse().map(layer =>
          <button type="button" aria-pressed={layer.id === selectedId} key={layer.id} onClick={() => select(layer)}>{layer.name}</button>,
        )}</div>
        {selected && <div className="motion-actions">
          <button disabled={layers.at(-1)?.id === selected.id} onClick={() => reorder(1)}>Subir</button>
          <button disabled={layers[0]?.id === selected.id} onClick={() => reorder(-1)}>Descer</button>
          <button onClick={removeLayer}>Excluir</button>
        </div>}
        <h2>Quadro</h2>
        <label>Formato<select value={formatOf(composition)}
          onChange={event => setComposition(value => withFormat(value, event.target.value as FrameFormat))}>
          {FRAME_FORMATS.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
        </select></label>
        {composition.version === 1 && <>
        <h2>Composição</h2>
        <NumberField label="Duração (quadros)" value={composition.durationFrames} min={minDuration} max={CLIP_LIMIT}
          onChange={durationFrames => {
            setFrame(value => Math.min(value, durationFrames - 1))
            setComposition(value => ({ ...value, durationFrames }))
          }} />
        <label>Fundo<input type="color" value={composition.background} onChange={event => setComposition(value => ({ ...value, background: event.target.value }))} /></label>
        </>}
      </section>
      <MotionPreview key={workspace.project.id} projectId={workspace.project.id} composition={composition} assets={workspace.assets}
        selected={selected} frame={frame} sceneId={scene?.id} onMove={updateKey} playing={playing} />
      {inspector}
    </div>
    {composition.version === 2 && <MotionAudio audio={composition.audio} assets={workspace.assets}
      duration={composition.durationFrames} change={changeAudio} attach={attachAudio} upload={event => void handleUpload(event)} />}
    <section className="motion-timeline" aria-label="Linha do tempo">
      <div className="motion-transport"><button type="button" onClick={togglePlay}>{playing ? 'Pausar' : 'Reproduzir'}</button>
        <span>{timeLabel(frame)} / {timeLabel(composition.durationFrames)}</span>
        <NumberField label="Quadro" value={frame} min={0} max={composition.durationFrames - 1}
          onChange={value => { setPlaying(false); setFrame(value) }} />
      </div>
      <input className="motion-scrubber" aria-label="Posição na linha do tempo" type="range" min={0} max={composition.durationFrames - 1} value={frame}
        onChange={event => { setPlaying(false); setFrame(event.target.valueAsNumber) }} />
      {scenes.length > 0 && <div className="motion-timeline-scenes" aria-label="Cenas na linha do tempo">
        {scenes.map(item => <button key={item.id} type="button" aria-pressed={item.id === scene?.id} title={item.name}
          style={{ flexGrow: item.durationFrames }}
          onClick={() => selectScene(item.id)}>{item.name}</button>)}
      </div>}
      {[...layers].reverse().map(layer => <div className="motion-track" key={layer.id}>
        <button onClick={() => select(layer)} title={layer.name} aria-pressed={layer.id === selectedId}
          style={{ left: (offset + layer.startFrame) / composition.durationFrames * 100 + '%',
            width: (layer.endFrame - layer.startFrame) / composition.durationFrames * 100 + '%' }}>{layer.name}</button>
        {layer.keys.map(item => <button type="button" className="motion-track-key" key={item.frame}
          aria-label={layer.name + ', quadro ' + (layer.startFrame + item.frame)}
          style={{ left: (offset + layer.startFrame + item.frame) / composition.durationFrames * 100 + '%' }}
          onClick={() => { setSelectedId(layer.id); setPlaying(false); setFrame(offset + layer.startFrame + item.frame) }} />)}
      </div>)}
    </section>
    </fieldset>
  </>
}
