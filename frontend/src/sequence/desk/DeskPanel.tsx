import { useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { useActivityArea } from '../../shared/editorActivity'
import { PanelShownContext } from '../base/usePlayhead'
import { useDesk } from './sequenceDesk'
import type { DockName } from './sequenceDesk'

/** Puts its content in a region of the screen. With `when`, it starts the first time that this is true and then stays, out of sight. */
export function Docked({ to, when = true, children }: { to: DockName; when?: boolean; children: ReactNode }) {
  const dock = useDesk().docks[to]
  const [started, setStarted] = useState(when)
  if (when && !started) setStarted(true)
  return dock && (started || when) ? createPortal(children, dock) : null
}

/**
 * A panel of the shelf. It stays while others are used: an import or an overlay being made goes on, and what was typed is still there.
 */
export function ShelfPanel({ tool, children }: { tool: string; children: ReactNode }) {
  const open = useDesk().tool === tool
  return <Docked to="shelf" when={open}><section className="shelf-panel" data-panel={tool} hidden={!open}>
    <PanelShownContext value={open}>{children}</PanelShownContext>
  </section></Docked>
}

const worked: DockName[] = ['stage', 'shelf', 'options', 'changes', 'pending', 'timeline', 'color', 'adjust', 'check', 'review']
/** Work on any region that the sequence fills is work on the sequence. */
export function DeskActivity({ projectId, revisionId }: { projectId: string; revisionId: string | null }) {
  const { docks } = useDesk()
  return worked.map(name => <DockActivity key={name} dock={docks[name] ?? null} projectId={projectId} revisionId={revisionId} />)
}
function DockActivity({ dock, projectId, revisionId }: { dock: HTMLElement | null; projectId: string; revisionId: string | null }) {
  useActivityArea(useMemo(() => ({ current: dock }), [dock]), 'sequence', projectId, revisionId)
  return null
}
