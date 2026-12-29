import type { Ref } from 'react'
import { ToolCards } from '../../sequence/tools/ToolCard'
import ToolButton from '../../sequence/tools/ToolButton'
import ToolIcon from '../../sequence/tools/ToolIcon'
import { cutsTools, groups, reviewTools, toolOf, toolsOf } from '../../sequence/tools/tools'
import type { Tool, ToolId } from '../../sequence/tools/tools'
import type { EditorDeskState } from './useEditorDesk'

/** The bar of «Editar»: the subjects, each with its icon and name. */
export function DeskRail({ state: { group, openGroup, desk } }: { state: EditorDeskState }) {
  return <nav className="desk-rail" aria-label="Ferramentas" hidden={desk.area !== 'edit'}>
    {groups.map(item => <button type="button" key={item.id} aria-pressed={item.id === group} title={item.phrase} onClick={() => openGroup(item.id)}>
      <ToolIcon name={item.icon} />{item.name}</button>)}
  </nav>
}

/** The tools of the chosen subject. One with its own list, as the music, opens it here, and the others of the subject stay on top. */
export function DeskShelf({ state: { group, desk, unavailable }, dock }: { state: EditorDeskState; dock: Ref<HTMLDivElement> }) {
  const about = groups.find(item => item.id === group)!
  const inside = toolsOf(group)
  const open = toolOf(desk.tool)
  const panel = Boolean(open && 'shelf' in open.opens)
  return <section className="desk-shelf" id="editing-transcription" tabIndex={-1} aria-label={about.name} hidden={desk.area !== 'edit'}>
    <header><h2>{about.name}</h2><p>{about.phrase}</p></header>
    {panel ? inside.length > 1 && <div className="shelf-tools" role="group" aria-label={`Ferramentas de ${about.name}`}>
      {inside.map(tool => <ToolButton key={tool.id} id={tool.id as ToolId} pressed={tool.id === desk.tool} disabled={Boolean(unavailable(tool))} onClick={() => desk.openTool(tool.id)} />)}
    </div> : <ToolCards tools={inside} active={desk.tool} unavailable={unavailable} onOpen={tool => desk.openTool(tool.id)} />}
    <div ref={dock} className="shelf-dock" hidden={!panel} />
  </section>
}

/** The list at the left of «Cortes» and of «Revisar», where each tool is a page of the area. */
export function DeskList({ state: { desk, place, unavailable }, area }: { state: EditorDeskState; area: 'cuts' | 'review' }) {
  const [tools, title] = area === 'cuts' ? [cutsTools, 'Cortes'] : [reviewTools, 'Revisar']
  const active = tools.find((tool: Tool) => 'cuts' in tool.opens ? tool.opens.cuts === place.cuts : 'review' in tool.opens && tool.opens.review === desk.check)
  return <nav className="desk-list" aria-label={title} data-list={area} hidden={desk.area !== area}>
    <ToolCards tools={tools} active={active?.id ?? ''} unavailable={unavailable} onOpen={tool => desk.openTool(tool.id)} />
  </nav>
}
