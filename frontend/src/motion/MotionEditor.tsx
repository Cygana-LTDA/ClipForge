import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, ReactNode } from 'react'
import { API, json, request } from './api'
import { FPS, transformAt } from './canvas.mjs'
import MotionPreview from './MotionPreview'
import { newLayer } from './defaults'
import type { Asset, Easing, Job, Key, Layer, Workspace } from './types'

const CLIP_LIMIT = 900
const LAYER_LIMIT = 24
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
const timeLabel = (frame: number) => (frame / FPS).toFixed(2).replace('.', ',') + ' s'

function NumberField({ label, value, min, max, step = 1, onChange }: {
  label: string; value: number; min: number; max: number; step?: number; onChange: (value: number) => void
}) {
  return <label>{label}
    <input type="number" value={value} min={min} max={max} step={step} onChange={event => {
      if (event.target.value !== '' && Number.isFinite(event.target.valueAsNumber)) {
        const input = event.target.valueAsNumber
        onChange(clamp(step === 1 ? Math.round(input) : input, min, max))
      }
    }} />
  </label>
}

export default function MotionEditor({ initial }: { initial: Workspace }) {
  const [workspace, setWorkspace] = useState(initial)
  const [composition, setComposition] = useState(initial.document)
  const [selectedId, setSelectedId] = useState(initial.document.layers.at(-1)?.id)
  const [frame, setFrame] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [jobId, setJobId] = useState(initial.renderJobId)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const playbackStart = useRef(0)
  const projectPath = '/motion/projects/' + workspace.project.id
  const selected = composition.layers.find(layer => layer.id === selectedId)
  const dirty = composition !== workspace.document
  const relative = selected ? clamp(frame - selected.startFrame, 0, selected.endFrame - selected.startFrame - 1) : 0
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

  function togglePlay() {
    playbackStart.current = frame === composition.durationFrames - 1 ? 0 : frame
    setPlaying(value => !value)
  }

  function select(layer: Layer) {
    setSelectedId(layer.id)
    setPlaying(false)
    if (frame < layer.startFrame || frame >= layer.endFrame) setFrame(layer.startFrame)
  }

  function updateLayer(update: Partial<Layer>) {
    setComposition(value => ({ ...value, layers: value.layers.map(layer => layer.id === selectedId ? { ...layer, ...update } : layer) }))
  }

  function updateKey(update: Partial<Key>) {
    if (!selected || !position) return
    if (!key && selected.keys.length >= 32) { setError('A camada atingiu o limite de 32 quadros-chave.'); return }
    const next = { ...position, frame: relative, easing: key?.easing ?? 'linear', ...update }
    updateLayer({ keys: [...selected.keys.filter(item => item.frame !== relative), next].sort((a, b) => a.frame - b.frame) })
    setPlaying(false)
    if (frame < selected.startFrame || frame >= selected.endFrame) setFrame(selected.startFrame + relative)
  }

  function addLayer(kind: Layer['kind'], asset?: Asset) {
    const layer = newLayer(kind, composition.durationFrames, asset)
    setComposition(value => ({ ...value, layers: [...value.layers, layer] }))
    select(layer)
  }

  function reorder(step: number) {
    const layers = [...composition.layers]
    const index = layers.findIndex(layer => layer.id === selectedId)
    if (index < 0 || !layers[index + step]) return
    const [layer] = layers.splice(index, 1)
    layers.splice(index + step, 0, layer)
    setComposition({ ...composition, layers })
  }

  function removeLayer() {
    const layers = composition.layers.filter(layer => layer.id !== selectedId)
    setComposition({ ...composition, layers })
    setSelectedId(layers.at(-1)?.id)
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
      addLayer(asset.kind, asset)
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
  const minDuration = Math.max(1, ...composition.layers.map(layer => layer.endFrame))
  const limit = composition.layers.length >= LAYER_LIMIT || busy
  let inspector: ReactNode = null
  if (selected && position) {
    const span = selected.endFrame - selected.startFrame
    const lastKey = selected.keys.at(-1)?.frame ?? 0
    const endLimit = selected.kind === 'video' && source
      ? Math.min(composition.durationFrames, selected.startFrame + source.durationFrames - selected.sourceStartFrame)
      : composition.durationFrames
    inspector = <div className="motion-inspector" aria-label="Inspetor da camada">
      <h2>Camada</h2>
      <label>Nome<input value={selected.name} maxLength={80} onChange={event => updateLayer({ name: event.target.value })} /></label>
      <div className="motion-fields">
        <NumberField label="Entrada (quadro)" value={selected.startFrame} min={0} max={composition.durationFrames - span}
          onChange={startFrame => updateLayer({ startFrame, endFrame: startFrame + span })} />
        <NumberField label="Saída (quadro)" value={selected.endFrame} min={selected.startFrame + lastKey + 1} max={endLimit}
          onChange={endFrame => updateLayer({ endFrame })} />
        <NumberField label="Largura" value={selected.width} min={1} max={2160} onChange={width => updateLayer({ width })} />
        <NumberField label="Altura" value={selected.height} min={1} max={3840} onChange={height => updateLayer({ height })} />
        {selected.kind !== 'text' && <NumberField label="Cantos" value={selected.radius} min={0} max={540} onChange={radius => updateLayer({ radius })} />}
        {selected.kind === 'text' && <NumberField label="Tamanho da fonte" value={selected.fontSize} min={8} max={400} onChange={fontSize => updateLayer({ fontSize })} />}
        {(selected.kind === 'text' || selected.kind === 'shape') && <label>Cor<input type="color" value={selected.fill} onChange={event => updateLayer({ fill: event.target.value })} /></label>}
        {selected.kind === 'video' && source && <NumberField label="Início no vídeo" value={selected.sourceStartFrame} min={0}
          max={source.durationFrames - span} onChange={sourceStartFrame => updateLayer({ sourceStartFrame })} />}
      </div>
      {selected.kind === 'text' && <label>Texto<textarea maxLength={500} rows={3} value={selected.text ?? ''} onChange={event => updateLayer({ text: event.target.value })} /></label>}
      <h2>Quadros-chave</h2>
      <div className="motion-keys">{selected.keys.map(item => <button type="button" key={item.frame} aria-pressed={item.frame === relative}
        onClick={() => { setPlaying(false); setFrame(selected.startFrame + item.frame) }}>{selected.startFrame + item.frame}</button>)}</div>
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
      {job.status === 'completed' && <><span>MP4 pronto{dirty && ' da revisão salva'}</span><a href={API + '/motion/renders/' + job.id}>Salvar MP4</a></>}
      {activeJob && <><span>{job.status === 'queued' ? 'Na fila' : 'Renderizando'}</span><progress max={100} value={job.progress} /><button onClick={() => void cancel()}>Cancelar</button></>}
      {job.status === 'failed' && <span>{job.errorMessage ?? 'O render falhou.'}</span>}
      {job.status === 'cancelled' && <span>Render cancelado.</span>}
    </div>}
    <fieldset className="motion-editor-fields" disabled={busy}>
    <div className="motion-workspace">
      <section className="motion-layers">
        <h2>Camadas</h2>
        <div className="motion-actions">
          <button disabled={limit} onClick={() => addLayer('text')}>Texto</button>
          <button disabled={limit} onClick={() => addLayer('shape')}>Forma</button>
          <label className="motion-upload">Imagem ou vídeo<input type="file" accept="image/png,image/jpeg,video/mp4" disabled={limit} onChange={event => void handleUpload(event)} /></label>
        </div>
        {workspace.assets.length > 0 && <label>Arquivos do projeto<select value="" disabled={limit} onChange={event => {
          const asset = workspace.assets.find(item => item.id === event.target.value)
          if (asset) addLayer(asset.kind, asset)
        }}><option value="">Adicionar arquivo existente</option>{workspace.assets.map(asset => <option key={asset.id} value={asset.id}>{asset.name}</option>)}</select></label>}
        <div className="motion-layer-list">{[...composition.layers].reverse().map(layer =>
          <button type="button" aria-pressed={layer.id === selectedId} key={layer.id} onClick={() => select(layer)}>{layer.name}</button>,
        )}</div>
        {selected && <div className="motion-actions">
          <button disabled={composition.layers.at(-1)?.id === selected.id} onClick={() => reorder(1)}>Subir</button>
          <button disabled={composition.layers[0]?.id === selected.id} onClick={() => reorder(-1)}>Descer</button>
          <button onClick={removeLayer}>Excluir</button>
        </div>}
        <h2>Composição</h2>
        <NumberField label="Duração (quadros)" value={composition.durationFrames} min={minDuration} max={CLIP_LIMIT}
          onChange={durationFrames => {
            setFrame(value => Math.min(value, durationFrames - 1))
            setComposition(value => ({ ...value, durationFrames }))
          }} />
        <label>Fundo<input type="color" value={composition.background} onChange={event => setComposition(value => ({ ...value, background: event.target.value }))} /></label>
      </section>
      <MotionPreview key={workspace.project.id} projectId={workspace.project.id} composition={composition} assets={workspace.assets}
        selected={selected} frame={frame} onMove={updateKey} playing={playing} />
      {inspector}
    </div>
    <section className="motion-timeline" aria-label="Linha do tempo">
      <div className="motion-transport"><button type="button" onClick={togglePlay}>{playing ? 'Pausar' : 'Reproduzir'}</button>
        <span>{timeLabel(frame)} / {timeLabel(composition.durationFrames)}</span>
        <NumberField label="Quadro" value={frame} min={0} max={composition.durationFrames - 1}
          onChange={value => { setPlaying(false); setFrame(value) }} />
      </div>
      <input className="motion-scrubber" aria-label="Posição na linha do tempo" type="range" min={0} max={composition.durationFrames - 1} value={frame}
        onChange={event => { setPlaying(false); setFrame(event.target.valueAsNumber) }} />
      {[...composition.layers].reverse().map(layer => <div className="motion-track" key={layer.id}>
        <button onClick={() => select(layer)} title={layer.name} aria-pressed={layer.id === selectedId}
          style={{ left: layer.startFrame / composition.durationFrames * 100 + '%',
            width: (layer.endFrame - layer.startFrame) / composition.durationFrames * 100 + '%' }}>{layer.name}</button>
        {layer.keys.map(item => <button type="button" className="motion-track-key" key={item.frame}
          aria-label={layer.name + ', quadro ' + (layer.startFrame + item.frame)}
          style={{ left: (layer.startFrame + item.frame) / composition.durationFrames * 100 + '%' }}
          onClick={() => { setSelectedId(layer.id); setPlaying(false); setFrame(layer.startFrame + item.frame) }} />)}
      </div>)}
    </section>
    </fieldset>
  </>
}
