import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import Problem from '../base/Problem'
import JobWaitReason from '../../shared/JobWaitReason'
import { requestResponse } from '../../shared/projectMedia'
import { boardWidth } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { animationApi, apiRoot, errorText, isAbort } from '../../animation/animationApi'
import type { AnimationProject, AnimationRevision, RenderStatus } from '../../animation/animationApi'
import type { GraphicsItem, GraphicsOperation } from '../base/sequenceAssembly'
import NumberField from '../base/NumberField'
import { SecondsInput, TimeField } from '../base/SequenceTimeFields'
import { clockText, lengthText, spanText } from '../base/sequenceTime'
import { useLiveForm } from '../base/useLiveForm'
import { useOpening } from '../base/useOpening'
import { useMarker } from '../base/usePlayhead'
import { plainReason } from '../../shared/plainReason'

/**
 * Graphics track of the sequence (clipforge.sequence-document v5, docs/index.html#animacao-overlay): picks a saved
 * animation revision and a frame range, asks the local API for its overlay (render profile `overlay`, RGBA MOV, no
 * audio) and stages `put-graphics` / `delete-graphics` in the assembly batch. The overlay job must be completed
 * before the item is accepted: the API pins its hash in the sequence document, so preview and export read the same
 * file. Rendering, progress and cancellation stay visible here; only the local API is called.
 */

type OverlayStatus = Omit<RenderStatus, 'profile'> & { profile: string; overlay?: { startFrame: number; endFrame: number } }

const terminal = (status: string) => status === 'completed' || status === 'failed' || status === 'cancelled'
const stageLabels: Record<string, string> = {
  preparing: 'preparando', capture: 'desenhando a animação', pack: 'juntando as imagens', probing: 'conferindo o arquivo',
}

async function startOverlay(project: string, revision: string, startFrame: number, endFrame: number) {
  const response = await fetch(`${apiRoot}/animation/projects/${project}/revisions/${revision}/renders`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ profile: 'overlay', startFrame, endFrame }),
  }).catch(() => { throw new Error('A API local não respondeu. Inicie o ClipForge (scripts/start.ps1).') })
  const body = await response.json().catch(() => ({})) as OverlayStatus & {
    code?: string; error?: string; issues?: { code: string; path: string; message: string }[]
  }
  if (!response.ok) {
    const issues = body.issues?.map(issue => `${issue.code} em ${issue.path || '/'}: ${issue.message}`).join(' ')
    throw new Error(`${body.code ?? `http.${response.status}`}: ${body.error ?? 'Não foi possível preparar a animação.'}${issues ? ` ${issues}` : ''}`)
  }
  return body
}

export default function SequenceGraphicsEditor({ items, chosen, duration, canStage }: {
  items: GraphicsItem[]
  /** The one chosen on the timeline. */
  chosen?: string; duration: number; canStage: boolean
}) {
  const [followed, setFollowed] = useState<string>()
  const [projects, setProjects] = useState<AnimationProject[] | null>(null)
  const [projectId, setProjectId] = useState('')
  const [revisions, setRevisions] = useState<AnimationRevision[] | null>(null)
  const [revisionId, setRevisionId] = useState('')
  const [itemId, setItemId] = useState('')
  // How many new ones went from here: each begins with empty fields.
  const [made, setMade] = useState(0)
  const [range, setRange] = useState<{ from?: number; to?: number }>({ from: 0, to: 30 })
  const [job, setJob] = useState<OverlayStatus | null>(null)
  const [busy, setBusy] = useState<'' | 'catalog' | 'start' | 'cancel'>('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const follow = useRef<AbortController | null>(null)
  const item = items.find(entry => entry.id === itemId)
  const revision = revisions?.find(entry => entry.id === revisionId)
  const ready = job?.job.status === 'completed' && job.revisionId === revisionId &&
    job.overlay?.startFrame === range.from && job.overlay?.endFrame === range.to
  const { from, to } = range
  const form = useRef<HTMLFormElement>(null)
  // The file of what is there is ready: only another stretch of an animation has to be prepared, and comes in by the button.
  const placed = item !== undefined && revisionId === item.animationRevisionId && from === item.fromFrame && to === item.toFrame
  const opening = useOpening(itemId)
  const held = opening.held && item !== undefined
  const live = useLiveForm(form, { read, on: placed && !held, about: itemId })
  const running = job !== null && !terminal(job.job.status)

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setBusy('catalog')
      void animationApi.projects(controller.signal)
        .then(result => { setProjects(result); setError('') })
        .catch(reason => { if (!isAbort(reason)) setError(errorText(reason)) })
        .finally(() => { if (!controller.signal.aborted) setBusy('') })
    }, 0)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [])

  useEffect(() => {
    if (!projectId) return
    const controller = new AbortController()
    void animationApi.project(projectId, controller.signal)
      .then(detail => setRevisions(detail.revisions))
      .catch(reason => { if (!isAbort(reason)) setError(errorText(reason)) })
    return () => controller.abort()
  }, [projectId])

  useEffect(() => () => follow.current?.abort(), [])

  // Follows the overlay job like the Studio's render panel: long poll while queued, one read per second while it runs.
  async function track(first: OverlayStatus) {
    follow.current?.abort()
    const controller = new AbortController()
    follow.current = controller
    let current = first
    setJob(current)
    try {
      while (!terminal(current.job.status)) {
        if (current.job.status === 'queued') current = await animationApi.waitRender(current.job.id, controller.signal) as OverlayStatus
        else {
          await new Promise<void>((resolve, reject) => {
            const timer = window.setTimeout(resolve, 1000)
            controller.signal.addEventListener('abort', () => { window.clearTimeout(timer); reject(new DOMException('aborted', 'AbortError')) },
              { once: true })
          })
          current = await animationApi.render(current.job.id, controller.signal) as OverlayStatus
        }
        if (controller.signal.aborted) return
        setJob(current)
      }
      if (current.job.status === 'completed') setNotice('Animação pronta. Escolha onde ela entra e ponha no vídeo.')
    } catch (reason) {
      if (!isAbort(reason)) setError(errorText(reason))
    }
  }

  async function render() {
    if (!projectId || !revisionId || from === undefined || to === undefined) return
    setBusy('start'); setError(''); setNotice('')
    try {
      await track(await startOverlay(projectId, revisionId, from, to))
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setBusy('')
    }
  }

  async function cancel() {
    if (!job) return
    setBusy('cancel')
    try {
      follow.current?.abort()
      setJob(await animationApi.cancelRender(job.job.id) as OverlayStatus)
      setNotice('Cancelado. O que estava pela metade foi apagado.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setBusy('')
    }
  }

  if (chosen !== followed) {
    setFollowed(chosen)
    if (items.some(entry => entry.id === chosen)) choose(chosen!)
  }

  function choose(id: string) {
    const chosen = items.find(entry => entry.id === id)
    setItemId(chosen?.id ?? '')
    setJob(null); setError(''); setNotice('')
    if (!chosen) return
    setProjectId(chosen.animationProjectId)
    setRevisionId(chosen.animationRevisionId)
    setRange({ from: chosen.fromFrame, to: chosen.toFrame })
  }

  async function stage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (placed) { live.settle(); return }
    if (!canStage || !ready) return
    try {
      setError('')
      if (await live.keep(read()!) && !item) { setItemId(''); setMade(made + 1); setNotice('') }
    } catch (reason) { setError((reason as Error).message) }
  }
  function read(own = form.current!): GraphicsOperation | null {
    if (from === undefined || to === undefined) return null
    const fields = new FormData(own)
    const startFrame = Number(fields.get('startFrame'))
    const opacity = Number(fields.get('opacity')) / 100
    if (startFrame < 0 || startFrame + to - from > duration) throw new Error('A animação precisa caber inteira no vídeo: escolha um começo mais cedo.')
    return {
      op: 'put-graphics', id: item?.id ?? crypto.randomUUID(), animationProjectId: projectId, animationRevisionId: revisionId,
      fromFrame: from, toFrame: to, startFrame, ...(opacity < 1 && { opacity }),
    }
  }

  return <div className="sequence-graphics">
    <p>Um pedaço de uma animação feita no ClipForge entra por cima do vídeo e do B-roll, e por baixo das legendas. Não tem som.</p>
    {items.length > 0 && <label>Qual animação
      <select value={item?.id ?? ''} onChange={event => choose(event.target.value)}>
        <option value="">Uma nova</option>
        {items.map(entry => <option key={entry.id} value={entry.id}>
          {spanText(entry.startFrame, entry.endFrame)}</option>)}
      </select>
    </label>}
    {itemId && !item && <p role="alert">A animação que você estava mudando saiu da montagem. O que está escrito aqui entra como uma nova.</p>}
    {busy === 'catalog' && <p role="status">Carregando projetos de animação…</p>}
    <form ref={form} className="sequence-form" onSubmit={event => void stage(event)}>
      <fieldset disabled={!canStage || held || duration === 0}>
        <div className="assembly-pair">
          <label>Animação
            <select value={projectId} required onChange={event => {
              setProjectId(event.target.value); setRevisions(null); setRevisionId(''); setJob(null); setError('')
            }}>
              <option value="">Escolha uma animação</option>
              {projects?.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
              {projectId && !projects?.some(project => project.id === projectId) && <option value={projectId}>Projeto {projectId.slice(0, 8)}</option>}
            </select>
          </label>
          <label>Versão gravada
            <select value={revisionId} required disabled={!revisions} onChange={event => { setRevisionId(event.target.value); setJob(null) }}>
              <option value="">Escolha uma versão</option>
              {revisions?.map(entry => <option key={entry.id} value={entry.id}>
                Versão {entry.number} · {entry.durationFrames == null ? 'sem duração' : lengthText(entry.durationFrames)}</option>)}
            </select>
          </label>
        </div>
        <div className="assembly-pair">
          <label>Da animação, usar de (segundos)<SecondsInput frames={from} max={(revision?.durationFrames ?? 1) - 1}
            onFrames={next => { setRange(previous => ({ ...previous, from: next })); setJob(null) }} /></label>
          <label>até (segundos)<SecondsInput frames={to} min={1} max={revision?.durationFrames ?? undefined}
            onFrames={next => { setRange(previous => ({ ...previous, to: next })); setJob(null) }} /></label>
        </div>
        <div className="assembly-actions">
          <button type="button" className="secondary" disabled={!revision || from === undefined || to === undefined || to <= from || running || busy === 'start'}
            onClick={() => void render()}>{busy === 'start' ? 'Pedindo…' : 'Preparar este pedaço'}</button>
          {running && <button type="button" className="secondary" disabled={busy === 'cancel'} onClick={() => void cancel()}>
            {busy === 'cancel' ? 'Cancelando…' : 'Cancelar'}</button>}
        </div>
        {running && <p role="status">Animação: {job.job.status === 'queued' ? 'na fila' : stageLabels[job.job.stage ?? ''] ?? 'preparando'}
          {' · '}<progress max={100} value={job.job.progress} aria-label="Progresso da animação" /> {job.job.progress}%</p>}
        {job && <JobWaitReason jobId={job.job.id} status={job.job.status} />}
        {job?.job.status === 'failed' && <p role="alert">A animação falhou: {plainReason(job.failure?.message ?? job.job.errorMessage ?? '')}</p>}
        <PlacementFields key={itemId ? `${itemId} ${opening.round}` : `nova ${made}`} item={item} duration={duration} />
        <div className="assembly-actions">
          {!placed && <button type="submit" className="primary" disabled={!ready}>{item ? 'Trocar' : 'Pôr no vídeo'}</button>}
          {item && <button type="button" className="secondary" onClick={() => {
            void live.keep({ op: 'delete-graphics', id: item.id })
            setItemId('')
          }}>Tirar esta animação</button>}
        </div>
        {placed && <p className="form-live">O começo e a opacidade mudam na hora e já ficam gravados. «Desfazer» volta.</p>}
        {!ready && !placed && revision && <p>Prepare este pedaço antes de pôr no vídeo. Se ele já foi preparado, é na hora.</p>}
      </fieldset>
    </form>
    {notice && <p role="status">{notice}</p>}
    {(error || live.problem) && <Problem>{error || live.problem}</Problem>}
  </div>
}

function PlacementFields({ item, duration }: { item?: GraphicsItem; duration: number }) {
  const [typed, setTyped] = useState(false)
  const marker = useMarker(0, duration - 1, 0, typed)
  return <div className="assembly-pair">
    <TimeField follows label="Entra no vídeo em" name="startFrame" max={Math.max(0, duration - 1)} initial={item?.startFrame ?? marker} from={0} onFrames={() => setTyped(true)} />
    <NumberField label="Opacidade (100 cobre tudo)" name="opacity" min={1} max={100} initial={Math.round((item?.opacity ?? 1) * 100)} />
  </div>
}

export function SequenceGraphicsPreview({ path, body, items, duration }: {
  path: string; body: string; items: GraphicsItem[]; duration: number
}) {
  const { format } = useSequenceScreen()
  const [chosen, setChosen] = useState(items[0].id)
  const [image, setImage] = useState('')
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const item = items.find(entry => entry.id === chosen) ?? items[0]
  // Same frames as the API's board (SequenceOperationPreview.RenderGraphicsPreviewAsync).
  const frames = Array.from(new Set([item.startFrame - 1, item.startFrame, item.endFrame - 1, item.endFrame]
    .filter(frame => frame >= 0 && frame < duration)))
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => () => { if (image) URL.revokeObjectURL(image) }, [image])

  async function render() {
    const controller = new AbortController()
    pending.current = controller
    setFailure('')
    setBusy(true)
    try {
      const response = await requestResponse(`${path}/operations/preview/graphics/${item.id}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body, signal: controller.signal,
      })
      const png = await response.blob()
      if (!controller.signal.aborted) setImage(URL.createObjectURL(png))
    } catch (reason) {
      if (!controller.signal.aborted) setFailure((reason as Error).message)
    } finally {
      if (pending.current === controller) setBusy(false)
    }
  }

  return <section className="sequence-zoom-preview assembly-fields" aria-label="A animação sobre o vídeo">
    <h3>A animação sobre o vídeo</h3>
    {items.length > 1 && <label>Qual animação<select value={chosen} disabled={busy} onChange={event => {
      setChosen(event.target.value); setImage(''); setFailure('')
    }}>
      {items.map(entry => <option key={entry.id} value={entry.id}>{spanText(entry.startFrame, entry.endFrame)}</option>)}
    </select></label>}
    {!image && <div className="assembly-actions">
      <button type="button" className="secondary" disabled={busy} onClick={() => void render()}>Ver as imagens</button>
      {busy && <button type="button" className="secondary" onClick={() => pending.current?.abort()}>Cancelar</button>}
    </div>}
    {busy && <p role="status">Preparando as imagens…</p>}
    {failure && <p role="alert">{failure}</p>}
    {image && <figure style={{ maxWidth: boardWidth(format, frames.length) }}>
      <img src={image} alt={`O vídeo em ${frames.map(clockText).join('; ')}, da esquerda para a direita`} />
      <figcaption style={{ gridTemplateColumns: `repeat(${frames.length}, minmax(0, 1fr))` }}>
        {frames.map(frame => <span key={frame}>{clockText(frame)} · {frame < item.startFrame ? 'Antes' : frame >= item.endFrame ? 'Depois' : 'Durante'}</span>)}
      </figcaption>
    </figure>}
  </section>
}
