import { useCallback, useEffect, useMemo } from 'react'
import type { RefObject } from 'react'
import { ActivitySession } from './activitySession'
import type { ActivitySurface } from './activitySession'
import { productionMediaApi } from './productionMediaApi'

// Active time and interventions of the person editing (docs/index.html#atividade-editor). An event says when, which command
// and on which revision; it never carries text, values or what is on screen. It only goes to the local API.

export { activityEnabled, setActivityEnabled } from './activitySession'
export type { ActivitySurface } from './activitySession'
export type ActivityTotals = {
  activeSeconds: number; idleSeconds: number; commands: number; interventions: number; commandsOnUnknownOrigin: number
  undos: number; refusals: number; commandsByType: Record<string, number>
}
export type ActivityReport = { idleLimitSeconds: number; totals: ActivityTotals; sessions: unknown[] }

/** Tells the API that a sequence or clip revision was written by the person at the editor, not by an agent or script. */
export const editorClientHeader = { 'X-ClipForge-Client': 'editor' }

// One session per editor and page load, kept outside React so a remounted panel continues it.
const sessions = new Map<string, ActivitySession>()
function sessionOf(surface: ActivitySurface, projectId: string) {
  const key = `${surface}:${projectId}`
  let session = sessions.get(key)
  if (!session) { session = new ActivitySession(productionMediaApi, surface, projectId); sessions.set(key, session) }
  return session
}

export type RecordActivity = (kind: 'command' | 'refusal', command: string, revisionId?: string | null) => void

export function useEditorActivity(surface: ActivitySurface, projectId: string): RecordActivity {
  return useCallback((kind, command, revisionId) => sessionOf(surface, projectId).record(kind, revisionId, command), [surface, projectId])
}

/** Signs of a person at work inside the editor. A playing video counts: watching the cut is part of editing it. */
const signs = ['pointerdown', 'pointermove', 'keydown', 'input', 'wheel', 'timeupdate'] as const

export function useActivityArea(area: RefObject<HTMLElement | null>, surface: ActivitySurface, projectId: string, revisionId?: string | null) {
  useEffect(() => {
    const element = area.current
    if (!element) return
    const mark = () => { if (!document.hidden) sessionOf(surface, projectId).record('interaction', revisionId) }
    // Capture, because media events do not bubble.
    for (const sign of signs) element.addEventListener(sign, mark, { capture: true, passive: true })
    return () => { for (const sign of signs) element.removeEventListener(sign, mark, { capture: true }) }
  }, [area, surface, projectId, revisionId])
}

export function useActivityReport(surface: ActivitySurface, projectId: string) {
  return useMemo(() => {
    const path = `${productionMediaApi}/editor-activity/report?surface=${surface}&projectId=${encodeURIComponent(projectId)}`
    return {
      jsonUrl: path, textUrl: `${path}&format=text`,
      async read() {
        await sessionOf(surface, projectId).flush()
        const response = await fetch(path)
        if (!response.ok) throw new Error('Não foi possível ler a atividade do editor.')
        return await response.json() as ActivityReport
      },
    }
  }, [surface, projectId])
}
