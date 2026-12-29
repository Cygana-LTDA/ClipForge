import type { Tool, ToolId } from './tools'
import ToolExample from './ToolExample'
import ToolIcon from './ToolIcon'

/** A tool on the shelf: the example, the icon, the name and what it does. */
export default function ToolCard({ tool, active, disabled, why, onOpen }: {
  tool: Tool; active?: boolean; disabled?: boolean
  /** Why it cannot be used now, in the place of the phrase. */
  why?: string
  onOpen: () => void
}) {
  return <button type="button" className="tool-card" data-tool={tool.id} aria-pressed={active} disabled={disabled} onClick={onOpen}>
    <ToolExample id={tool.id as ToolId} />
    <span className="tool-card-name"><ToolIcon name={tool.icon} />{tool.name}</span>
    <small>{why ?? tool.phrase}</small>
  </button>
}

export function ToolCards({ tools, active, unavailable, onOpen }: {
  tools: readonly Tool[]; active?: string; unavailable?: (tool: Tool) => string | undefined; onOpen: (tool: Tool) => void
}) {
  return <ul className="tool-cards">{tools.map(tool => {
    const why = unavailable?.(tool)
    return <li key={tool.id}><ToolCard tool={tool} active={active === undefined ? undefined : active === tool.id} disabled={Boolean(why)} why={why} onOpen={() => onOpen(tool)} /></li>
  })}</ul>
}
