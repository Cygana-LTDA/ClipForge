import { useEffect, useState } from 'react'
import type { MarkSource } from './ColorMarker'
import { projectPath } from '../shared/navigation'
import { request } from '../shared/projectMedia'
import type { Project } from '../shared/projectMedia'
import type { RevisionInfo, SequenceRevision } from '../sequence/base/sequenceAssembly'
import { fetchPicture, reasonOf } from './sequenceColorApi'
import type { RecordingColor } from './sequenceColorApi'
import { awayConversion, awayOf, segmentsOf } from './sequenceColorAway'
import type { ColorCapabilities } from './sequenceColor'
import { hasOther } from './useColorAuto'
import type { ColorAutoState, Place } from './useColorAuto'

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
export default function ColorReference({ auto, place, onPlace, skin = false, segments, segmentId, known, over, sourceOf }: {
  auto: ColorAutoState; place: Place; onPlace: (place: Place) => void
  /** For the skin the shot is optional and shows the same person. For a match it is needed. */
  skin?: boolean; segments: Shown[]; segmentId: string; known: ColorCapabilities
  /** The colour of the whole sequence that is open. */
  over: string | null; sourceOf: (id: string) => MarkSource
}) {
  const { reference, away } = auto
  const able = segments.filter(({ id, refusal }) => !refusal && !(skin && id === segmentId))
  const alone = !hasOther(segments, segmentId)
  const right = skin ? 'Pele certa' : 'Cor certa', question = skin ? 'Qual trecho está com a pele certa?' : 'Qual trecho está com a cor certa?'
  const shown = away ? { source: away.source, says: `${right}: ${away.title}, de ${away.project}` }
    : reference ? { source: sourceOf(reference), says: `${right}: ${segments.find(({ id }) => id === reference)?.title}` } : null
  const go = (next: Place) => { onPlace(next); auto.setReference('') }
  return <>
    <fieldset className="color-targets"><legend>{skin ? <strong>3. A mesma pessoa em outro trecho, com a pele certa</strong> : 'Onde está o trecho com a cor certa?'}</legend>
      {skin && <label className="assembly-check"><input type="radio" name="color-reference" checked={place === 'none'} onChange={() => go('none')} /><span>Não usar outro trecho</span></label>}
      <label className="assembly-check"><input type="radio" name="color-reference" checked={place === 'here'} disabled={alone} onChange={() => go('here')} />
        <span>Neste projeto{alone && <small> (não há outro trecho aqui)</small>}</span></label>
      <label className="assembly-check"><input type="radio" name="color-reference" checked={place === 'away'} onChange={() => go('away')} />
        <span>Em outro projeto<small> (quando duas câmeras filmaram a mesma cena)</small></span></label>
    </fieldset>
    {place === 'away' ? <Elsewhere auto={auto} known={known} over={over} question={question} />
      : place === 'here' && <label>{question}<select value={reference} onChange={event => auto.setReference(event.target.value)}>
        <option value="">Escolha…</option>{able.map(({ id, title }) => <option key={id} value={id}>{title}{id === segmentId ? ' (este)' : ''}</option>)}</select></label>}
    {shown && <Still {...shown} />}
  </>
}

function Elsewhere({ auto, known, over, question }: { auto: ColorAutoState; known: ColorCapabilities; over: string | null; question: string }) {
  const { away, path } = auto
  const [projectId, setProjectId] = useState(away?.projectId ?? '')
  const [version, setVersion] = useState(away?.revisionId ?? '')
  const [chosen, setChosen] = useState(away?.segmentId ?? '')
  const [notLog, setNotLog] = useState(Boolean(away?.notLog))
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

  const shotOf = (id: string) => awayOf(project!, revision.value!, id, over)
  function choose(id: string, sure = false) {
    setChosen(id)
    setNotLog(sure)
    const missing = id && awayConversion(recording.value!, revision.value!.document, id, known)
    auto.setAway(!id || missing === 'needed' || (missing === 'doubt' && !sure) ? null : { ...shotOf(id), ...(missing === 'doubt' && { notLog: true }) })
  }
  function restart(project: string, revisionId: string) {
    setProjectId(project)
    setVersion(revisionId)
    setChosen('')
    setNotLog(false)
    auto.setAway(null)
  }
  return <>
    {offered?.length === 0 ? <p className="color-note">Não há outro projeto. Importe a gravação da outra câmera em Projetos.</p>
      : offered && <label>Projeto<select value={projectId} onChange={event => restart(event.target.value, '')}>
        <option value="">Escolha…</option>{offered.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}</select></label>}
    {state.value && !state.value.currentRevisionId && <p className="color-note">Este projeto ainda não tem uma versão gravada. <OpenProject id={projectId} />, monte a sequência e grave.</p>}
    {state.value && state.value.history.length > 1 && <label>Versão<select value={revisionId} onChange={event => restart(projectId, event.target.value)}>
      {state.value.history.map(({ id, number, name }) => <option key={id} value={id}>v{number} · {name}{id === state.value!.currentRevisionId ? ' (atual)' : ''}</option>)}</select></label>}
    {segments && recording.value && <label>{question}<select value={chosen} onChange={event => choose(event.target.value)}>
      <option value="">Escolha…</option>{segments.map(({ id, title, refusal }) => <option key={id} value={id} disabled={Boolean(refusal)}>{title}{refusal && ` (${refusal})`}</option>)}</select></label>}
    {loading && <p role="status" className="color-note">Carregando…</p>}
    {failed && <div className="color-row"><p className="color-bad" role="alert">{failed.error}</p><button type="button" className="mini-button" onClick={failed.retry}>Tentar de novo</button></div>}
    {waits && <div className="color-card is-warning" role="alert">
      <p><strong>{waits === 'needed' ? 'Falta converter essa gravação.' : 'Essa gravação parece Log.'}</strong> {recording.value!.hint!.reason} <OpenProject id={projectId} />, converta este trecho em Cor e grave.</p>
      <div className="color-row"><button type="button" className="secondary" onClick={() => { restart(projectId, ''); state.retry() }}>Já gravei: ler de novo</button></div>
      {waits === 'doubt' && <>
        {!notLog && <Still source={shotOf(chosen).source} says="Uma imagem cinzenta e sem contraste é sinal de Log." />}
        <label className="assembly-check"><input type="checkbox" checked={notLog} onChange={event => choose(chosen, event.target.checked)} /><span>Quem gravou disse que não é Log. Usar assim mesmo.</span></label></>}
    </div>}
    {auto.away && <p className="color-note">O outro projeto é só lido. Nada muda nele.</p>}
  </>
}

const OpenProject = ({ id }: { id: string }) => <a href={projectPath(id)} target="_blank" rel="noreferrer">Abra esse projeto</a>

/** The middle of the shot, with the colour that enters the comparison. */
function Still({ source, says }: { source: MarkSource; says: string }) {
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
    {/* The place of the picture is there from the start: arriving, it would push down what the person is about to click. */}
    <div className="color-still-picture">{now?.picture ? <img src={now.picture} alt="" /> : <p role="status" className="color-note">{now?.error ?? 'Carregando a imagem…'}</p>}</div>
    <figcaption>{says}</figcaption>
  </figure>
}
