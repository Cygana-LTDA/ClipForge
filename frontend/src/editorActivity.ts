import { useCallback, useEffect, useMemo } from 'react'
import type { RefObject } from 'react'
import { productionMediaApi } from './productionMediaApi'
import type { TimelineDocument } from './productionTimelineApi'

// Active time and interventions of the person editing (docs/index.html#producao-editor). An event says when, which command
// and on which revision; it never carries text, values or what is on screen. It only goes to the local API.

export type ActivitySurface = 'sequence' | 'timeline'
type ActivityEvent = { sequence: number; at: string; kind: 'interaction' | 'command' | 'refusal'; command?: string; revisionId?: string }
export type ActivityTotals = {
  activeSeconds: number; idleSeconds: number; commands: number; interventions: number; commandsOnUnknownOrigin: number
  undos: number; refusals: number; commandsByType: Record<string, number>
}
export type ActivityReport = { idleLimitSeconds: number; totals: ActivityTotals; sessions: unknown[] }

/** Tells the API that a sequence revision was written by the person at the editor, not by an agent or script. */
export const editorClientHeader = { 'X-ClipForge-Client': 'editor' }

const preference = 'clipforge.editor-activity'
const interactionEveryMs = 5_000
const flushEveryMs = 15_000
const batchLimit = 300 // fits the 64 KiB a browser allows for a request that outlives the page
const pendingLimit = 5_000

export const activityEnabled = () => localStorage.getItem(preference) !== 'off'
export const setActivityEnabled = (enabled: boolean) => localStorage.setItem(preference, enabled ? 'on' : 'off')

class ActivitySession {
  private readonly id = crypto.randomUUID()
  private readonly surface: ActivitySurface
  private readonly projectId: string
  private next = 0
  private lastInteraction = 0
  private pending: ActivityEvent[] = []
  private sending?: Promise<void>

  constructor(surface: ActivitySurface, projectId: string) {
    this.surface = surface
    this.projectId = projectId
    window.setInterval(() => void this.flush(), flushEveryMs)
    window.addEventListener('pagehide', () => void this.send(true))
  }

  record(kind: ActivityEvent['kind'], revisionId?: string | null, command?: string) {
    // A browser under automation is an agent at work, and its minutes are not a person's.
    if (!activityEnabled() || navigator.webdriver) return
    const now = Date.now()
    if (kind === 'interaction') {
      // Compares both ways: a clock set back must not silence the session.
      if (Math.abs(now - this.lastInteraction) < interactionEveryMs) return
      this.lastInteraction = now
    }
    this.pending.push({ sequence: this.next++, at: new Date(now).toISOString(), kind, command, revisionId: revisionId ?? undefined })
    if (this.pending.length > pendingLimit) this.pending.splice(0, this.pending.length - pendingLimit)
  }

  flush() {
    this.sending ??= this.send(false).finally(() => { this.sending = undefined })
    return this.sending
  }

  private async send(leaving: boolean) {
    do {
      const events = this.pending.slice(0, batchLimit)
      if (!events.length) return
      try {
        const response = await fetch(`${productionMediaApi}/editor-activity/events`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: leaving,
          body: JSON.stringify({
            contract: 'clipforge.editor-activity-events', version: 1, sessionId: this.id, surface: this.surface,
            projectId: this.projectId, events,
          }),
        })
        // A server failure keeps the batch: the API recognises an event it already stored. A refusal would only repeat.
        if (response.status >= 500 || response.status === 429 || response.status === 408) return
        if (!response.ok) console.warn('A API recusou eventos de atividade do editor.', await response.text())
      } catch { return } // Measuring must never get in the way of editing.
      const sent = new Set(events)
      this.pending = this.pending.filter(event => !sent.has(event))
    } while (!leaving)
  }
}

// One session per editor and page load, kept outside React so a remounted panel continues it.
const sessions = new Map<string, ActivitySession>()
function sessionOf(surface: ActivitySurface, projectId: string) {
  const key = `${surface}:${projectId}`
  let session = sessions.get(key)
  if (!session) { session = new ActivitySession(surface, projectId); sessions.set(key, session) }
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

const same = (left: unknown, right: unknown) => JSON.stringify(left) === JSON.stringify(right)

/** What a saved timeline draft changed, one command per scene and kind, without the values. */
export function timelineEdits(base: TimelineDocument | undefined, next: TimelineDocument): string[] {
  const edits: string[] = []
  const before = new Map(base?.scenes.map(scene => [scene.paragraphId, scene]))
  let reloaded = !base || base.narrationRevisionId !== next.narrationRevisionId || base.scenes.length !== next.scenes.length
  for (const scene of next.scenes) {
    const prior = before.get(scene.paragraphId)
    if (!prior) { reloaded = true; continue }
    if (prior.visualSelectionId !== scene.visualSelectionId || prior.visualAssetId !== scene.visualAssetId) reloaded = true
    if (prior.sourceInMilliseconds !== scene.sourceInMilliseconds) edits.push('scene-source-in')
    if (prior.imageMotion !== scene.imageMotion) edits.push('scene-motion')
    if (prior.transition !== scene.transition || prior.transitionFrames !== scene.transitionFrames) edits.push('scene-transition')
    if (!same(prior.crop, scene.crop)) edits.push('scene-crop')
    if (!same(prior.keyframes, scene.keyframes)) edits.push('scene-keyframes')
  }
  if (reloaded) edits.push('load-selections')
  return edits
}
