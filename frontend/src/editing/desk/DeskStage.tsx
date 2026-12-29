import { API, formatTime } from '../../shared/projectMedia'
import type { Project } from '../../shared/projectMedia'
import type { StageView } from '../../sequence/desk/sequenceDesk'
import { clipCount } from '../cuts/cutNames'
import type { EditorDeskState } from './useEditorDesk'

const views: [StageView, string, string][] = [['edited', 'Editado', 'Com os cortes, a imagem, os textos e a música da montagem'], ['original', 'Original', 'A gravação inteira, como veio']]

/** The middle of the screen: the edited video, which the sequence draws in its dock, or the recording. */
export default function DeskStage({ project, state: { desk, dockOf, version, setPlayer } }: { project: Project; state: EditorDeskState }) {
  const cuts = desk.area === 'cuts'
  const showing = desk.changes && !cuts
  // Without a version there is nothing edited yet, and the cuts are chosen in the recording.
  const edited = desk.view === 'edited' && version.kind !== 'none' && !cuts
  return <section className="desk-stage" aria-label="Vídeo" hidden={desk.area === 'review'}>
    {version.kind !== 'none' && !cuts && !showing && <div className="stage-views" role="group" aria-label="O que aparece">
      {views.map(([id, name, about]) => <button key={id} type="button" aria-pressed={desk.view === id} title={about} onClick={() => desk.showView(id)}>{name}</button>)}
    </div>}
    <div ref={dockOf('stage')} className="stage-dock" hidden={showing || !edited} />
    <div className="stage-source" hidden={showing || edited}>
      <video ref={setPlayer} aria-label="Gravação original" controls preload="metadata" src={API + '/projects/' + project.id + '/video'} />
      <div className="project-summary">
        <h2>{project.name}</h2>
        <p><b>Gravação original, sem as edições</b> · {project.originalCreator || project.originalFileName} · {formatTime(project.durationSeconds)} · {project.width}×{project.height} · {clipCount(project.clips?.length ?? 0)} · {project.hasTranscript ? 'Transcrição pronta' : 'Sem transcrição'}</p>
      </div>
    </div>
    <div ref={dockOf('changes')} className="stage-changes" hidden={!showing} />
  </section>
}
