import type { Ref } from 'react'
import { API, formatTime } from '../../shared/projectMedia'
import type { Project } from '../../shared/projectMedia'
import { clipCount } from '../cuts/cutNames'
import type { EditorDeskState } from './useEditorDesk'

/** The middle of the screen. What plays here is always the recording: the edited video is made in «Revisar». */
export default function DeskStage({ project, state: { desk, setPlayer }, dock }: { project: Project; state: EditorDeskState; dock: Ref<HTMLDivElement> }) {
  const showing = desk.changes && desk.area !== 'cuts'
  return <section className="desk-stage" aria-label="Vídeo original" hidden={desk.area === 'review'}>
    <div className="stage-source" hidden={showing}>
      <video ref={setPlayer} aria-label="Gravação original" controls preload="metadata" src={API + '/projects/' + project.id + '/video'} />
      <div className="project-summary">
        <h2>{project.name}</h2>
        <p><b>Gravação original, sem as edições</b> · {project.originalCreator || project.originalFileName} · {formatTime(project.durationSeconds)} · {project.width}×{project.height} · {clipCount(project.clips?.length ?? 0)} · {project.hasTranscript ? 'Transcrição pronta' : 'Sem transcrição'}</p>
      </div>
    </div>
    <div ref={dock} className="stage-changes" hidden={!showing} />
  </section>
}
