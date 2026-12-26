import { useEffect, useState } from 'react'
import type { MarkSource } from './ColorMarker'
import { projectPath } from './navigation'
import { request } from './projectMedia'
import type { Project } from './projectMedia'
import type { RevisionInfo, SequenceRevision } from './sequenceAssembly'
import { fetchPicture, reasonOf } from './sequenceColorApi'
import type { RecordingColor } from './sequenceColorApi'
import { awayConversion, awayOf, segmentsOf } from './sequenceColorAway'
import type { ColorCapabilities } from './sequenceColor'
import type { ColorAutoState } from './useColorAuto'

type Shown = { id: string; title: string; refusal: string | null }

/** The answer of a route, asked for again when the route is another. Without a route nothing is asked. */
function useAnswer<T>(route: string): { value?: T; error: string; retry: () => void } {
  const [attempt, setAttempt] = useState(0)
  const [made, setMade] = useState<{ of: string; value?: T; error: string }>({ of: '', error: '' })
  const of = `${attempt} ${route}`
  useEffect(() => {
    if (!route) return
    const controller = new AbortController()
    request<T>(route, { signal: controller.signal }).then(value => { if (!controller.signal.aborted) setMade({ of, value, error: '' }) },
      reason => { if (!controller.signal.aborted) setMade({ of, error: reasonOf(reason) }) })
    return () => controller.abort()
  }, [route, of])
  return { ...(made.of === of ? made : { error: '' }), retry: () => setAttempt(attempt + 1) }
}

/** The shot that has the right colour: of this project, or of another one that is only read (docs/index.html#cor-outro-projeto). */
export default function ColorReference({ auto, segments, segmentId, known, over, sourceOf }: {
  auto: ColorAutoState; segments: Shown[]; segmentId: string; known: ColorCapabilities
  /** The colour of the whole sequence that is open. */
  over: string | null; sourceOf: (id: string) => MarkSource
}) {
  const { reference, away } = auto
  const able = segments.filter(({ refusal }) => !refusal)
  // The one that is open is not enough: it cannot be made equal to itself.
  const alone = able.length < 2
  const [other, setOther] = useState(Boolean(away) || alone)
  const shown = away ? { source: away.source, title: `${away.title}, de ${away.project}` }
    : reference ? { source: sourceOf(reference), title: segments.find(({ id }) => id === reference)?.title ?? '' } : null
  return <>
    <fieldset className="color-targets"><legend>Onde está o trecho com a cor certa?</legend>
      <label className="assembly-check"><input type="radio" name="color-reference" checked={!other} disabled={alone} onChange={() => { setOther(false); auto.setReference('') }} />
        <span>Neste projeto{alone && <small> (não há outro trecho aqui)</small>}</span></label>
      <label className="assembly-check"><input type="radio" name="color-reference" checked={other} onChange={() => { setOther(true); auto.setReference('') }} />
        <span>Em outro projeto<small> (quando duas câmeras filmaram a mesma cena)</small></span></label>
    </fieldset>
    {other ? <Elsewhere auto={auto} known={known} over={over} />
      : <label>Qual trecho está com a cor certa?<select value={reference} onChange={event => auto.setReference(event.target.value)}>
        <option value="">Escolha…</option>{able.map(({ id, title }) => <option key={id} value={id}>{title}{id === segmentId ? ' (este)' : ''}</option>)}</select></label>}
    {shown && <Still {...shown} />}
  </>
}

function Elsewhere({ auto, known, over }: { auto: ColorAutoState; known: ColorCapabilities; over: string | null }) {
  const { away, path } = auto
  const [projectId, setProjectId] = useState(away?.projectId ?? '')
  const [version, setVersion] = useState(away?.revisionId ?? '')
  const [chosen, setChosen] = useState(away?.segmentId ?? '')
  const projects = useAnswer<Project[]>('/projects')
  const root = projectId && `/projects/${projectId}/sequence`
  const state = useAnswer<{ currentRevisionId: string | null; history: RevisionInfo[] }>(root)
  const revisionId = version || (state.value?.currentRevisionId ?? '')
  const revision = useAnswer<SequenceRevision>(root && revisionId && `${root}/revisions/${revisionId}`)
  const recording = useAnswer<RecordingColor>(root && revisionId && `${root}/color/source`)
  const offered = projects.value?.filter(({ id }) => !path.toLowerCase().startsWith(`/projects/${id.toLowerCase()}/`))
  const project = offered?.find(({ id }) => id === projectId)
  const segments = revision.value && segmentsOf(revision.value.document)
  const waits = chosen && revision.value && recording.value ? awayConversion(recording.value, revision.value.document, chosen, known) : null
  const failed = [projects, state, revision, recording].find(({ error }) => error)
  const loading = !failed && (!projects.value || Boolean(projectId) && (!state.value || Boolean(revisionId) && (!revision.value || !recording.value)))

  function choose(id: string) {
    setChosen(id)
    const refused = id && awayConversion(recording.value!, revision.value!.document, id, known) === 'needed'
    auto.setAway(id && !refused ? awayOf(project!, revision.value!, id, over) : null)
  }
  function restart(project: string, revisionId: string) {
    setProjectId(project)
    setVersion(revisionId)
    setChosen('')
    auto.setAway(null)
  }
  return <>
    {offered?.length === 0 ? <p className="color-note">Não há outro projeto. Importe a gravação da outra câmera em Projetos.</p>
      : offered && <label>Projeto<select value={projectId} onChange={event => restart(event.target.value, '')}>
        <option value="">Escolha…</option>{offered.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}</select></label>}
    {state.value && !state.value.currentRevisionId && <p className="color-note">Este projeto ainda não tem uma versão gravada. <OpenProject id={projectId} />, monte a sequência e grave.</p>}
    {state.value && state.value.history.length > 1 && <label>Versão<select value={revisionId} onChange={event => restart(projectId, event.target.value)}>
      {state.value.history.map(({ id, number, name }) => <option key={id} value={id}>v{number} · {name}{id === state.value!.currentRevisionId ? ' (atual)' : ''}</option>)}</select></label>}
    {segments && recording.value && <label>Qual trecho está com a cor certa?<select value={chosen} onChange={event => choose(event.target.value)}>
      <option value="">Escolha…</option>{segments.map(({ id, title, refusal }) => <option key={id} value={id} disabled={Boolean(refusal)}>{title}{refusal && ` (${refusal})`}</option>)}</select></label>}
    {loading && <p role="status" className="color-note">Carregando…</p>}
    {failed && <div className="color-row"><p className="color-bad" role="alert">{failed.error}</p><button type="button" className="mini-button" onClick={failed.retry}>Tentar de novo</button></div>}
    {waits === 'needed' && <div className="color-card is-warning" role="alert"><p><strong>Falta converter essa gravação.</strong> {recording.value!.hint!.reason} <OpenProject id={projectId} />, converta este trecho em Cor e grave.</p>
      <div className="color-row"><button type="button" className="secondary" onClick={() => { restart(projectId, ''); state.retry() }}>Já gravei: ler de novo</button></div></div>}
    {waits === 'doubt' && <div className="color-card is-warning"><p><strong>Essa gravação pode ser Log.</strong> {recording.value!.hint!.reason} Se a imagem abaixo estiver cinzenta, converta-a antes no projeto dela.</p></div>}
    {chosen && !waits && <p className="color-note">O outro projeto é só lido. Nada muda nele.</p>}
  </>
}

const OpenProject = ({ id }: { id: string }) => <a href={projectPath(id)} target="_blank" rel="noreferrer">Abra esse projeto</a>

/** The middle of the shot, with the colour that enters the comparison. */
function Still({ source, title }: { source: MarkSource; title: string }) {
  const { url, colors } = source.url(source.startFrame + source.at)
  const [made, setMade] = useState<{ of: string; picture?: string; error?: string } | null>(null)
  const of = `${url} ${colors ?? ''}`
  useEffect(() => {
    const controller = new AbortController()
    let picture = ''
    fetchPicture(url, controller.signal, colors).then(blob => {
      if (controller.signal.aborted) return
      picture = URL.createObjectURL(blob)
      setMade({ of, picture })
    }, reason => { if (!controller.signal.aborted) setMade({ of, error: reasonOf(reason) }) })
    return () => { controller.abort(); URL.revokeObjectURL(picture) }
  }, [url, colors, of])
  const now = made?.of === of ? made : null
  return <figure className="color-still">
    {now?.picture ? <img src={now.picture} alt={`Referência: ${title}`} /> : <p role="status" className="color-note">{now?.error ?? 'Carregando a imagem…'}</p>}
    <figcaption>Cor certa: {title}</figcaption>
  </figure>
}
