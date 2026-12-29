import { useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { readLocation, subscribeLocation, workspacePaths } from '../../shared/navigation'
import ToolButton from '../../sequence/tools/ToolButton'
import ToolIcon from '../../sequence/tools/ToolIcon'
import ToolSearch from '../../sequence/tools/ToolSearch'
import { areas, toolOf } from '../../sequence/tools/tools'
import { anchorLink } from './deskArea'
import { useDeskKeys } from './useDeskKeys'
import type { EditorDeskState } from './useEditorDesk'

/** The top of the screen: the project, the four areas, the search of the tools and the final video. */
export default function DeskHeader({ state, picker, ready }: { state: EditorDeskState; picker?: ReactNode; ready: boolean }) {
  const { desk, unavailable, searching, setSearching } = state
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  useDeskKeys(id => { if (!unavailable(toolOf(id)!)) desk.openTool(id) }, desk.area === 'edit' || desk.area === 'color')
  return <header className="desk-header">
    <h1 className="visually-hidden">Edição</h1>
    <a className="desk-back" href={workspacePaths.editing} aria-label="Escolher outro projeto" title="Escolher outro projeto">←</a>
    {picker}
    {ready && <>
      <nav className="desk-areas" aria-label="Áreas da edição">
        {areas.map(area => <a key={area.id} href={anchorLink(location, area.anchor)} title={area.phrase} aria-current={area.id === desk.area ? 'page' : undefined}>
          <ToolIcon name={area.icon} />{area.name}</a>)}
      </nav>
      <div className="desk-actions">
        {(['undo', 'redo'] as const).map(id => <ToolButton key={id} id={id} disabled={Boolean(unavailable(toolOf(id)!))} onClick={() => desk.openTool(id)} />)}
        <ToolButton id="search" onClick={() => setSearching(true)}><kbd>Ctrl K</kbd></ToolButton>
        <ToolButton id="export" main disabled={Boolean(unavailable(toolOf('export')!))} onClick={() => desk.openTool('export')} />
      </div>
      {searching && <ToolSearch unavailable={unavailable} onClose={() => setSearching(false)} onOpen={tool => { setSearching(false); desk.openTool(tool.id) }} />}
    </>}
  </header>
}
