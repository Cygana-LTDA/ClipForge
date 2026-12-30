import type { ReactNode } from 'react'
import type { Project } from '../../shared/projectMedia'
import { useToolExamples } from '../../sequence/tools/toolExamples'
import DeskHeader from './DeskHeader'
import { DeskList, DeskRail, DeskShelf } from './DeskShelf'
import DeskStage from './DeskStage'
import type { EditorDeskState } from './useEditorDesk'
import './desk.css'

/**
 * The editing screen: it fills the window, and only what is inside a region scrolls. Every region stays in the page, out of sight in the
 * areas that do not use it, so a check that runs, a form half filled and the video go on while the person changes areas.
 */
export default function EditorDesk({ project, state, picker, notices, cuts }: {
  project: Project; state: EditorDeskState; picker?: ReactNode; notices: ReactNode; cuts: ReactNode
}) {
  const { desk, dockOf } = state
  const { area } = desk
  const examples = useToolExamples()
  return <div className="editor-desk" data-examples={examples ? 'on' : 'off'}>
    <DeskHeader state={state} picker={picker} ready />
    <div className="desk-notices">{notices}<div ref={dockOf('pending')} /></div>
    <div className="desk" data-area={area} data-alone={area === 'review' && (desk.check === 'context' || desk.check === 'accounts') || undefined}>
      <DeskRail state={state} />
      <DeskShelf state={state} dock={dockOf('shelf')} />
      <DeskList state={state} area="cuts" />
      <DeskList state={state} area="review" />
      <section className="desk-color" id="editing-color" tabIndex={-1} aria-label="Cor" ref={dockOf('color')} hidden={area !== 'color'} />
      <DeskStage project={project} state={state} />
      <section className="desk-cuts" aria-label="Cortes do vídeo" hidden={area !== 'cuts'}>{cuts}</section>
      <section className="desk-review" id="editing-review" tabIndex={-1} aria-label="Resultados" ref={dockOf('review')} hidden={area !== 'review'} />
      <aside className="desk-options" aria-label="Opções do que está escolhido" ref={dockOf('options')} hidden={area !== 'edit'} />
      <aside className="desk-options" aria-label="Ajustes de cor" ref={dockOf('adjust')} hidden={area !== 'color'} />
      <aside className="desk-options" aria-label="O que conferir" ref={dockOf('check')} hidden={area !== 'review'} />
      <section className="desk-timeline" id="editing-sequence" tabIndex={-1} aria-label="Linha do tempo" ref={dockOf('timeline')} hidden={area === 'cuts' || area === 'review'} />
    </div>
  </div>
}
