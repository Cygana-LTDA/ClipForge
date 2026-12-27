// The record of one editor in one page load: what is worth an event, and how events reach the local API
// (docs/index.html#atividade-editor). No React and no address of its own, so the tests run it in Node.

export type ActivitySurface = 'sequence' | 'timeline' | 'clip'
export type ActivityEvent = { sequence: number; at: string; kind: 'interaction' | 'command' | 'refusal'; command?: string; revisionId?: string }

const preference = 'clipforge.editor-activity'
const interactionEveryMs = 5_000
const flushEveryMs = 15_000
const batchLimit = 300 // fits the 64 KiB a browser allows for a request that outlives the page
const pendingLimit = 5_000

export const activityEnabled = () => localStorage.getItem(preference) !== 'off'
export const setActivityEnabled = (enabled: boolean) => localStorage.setItem(preference, enabled ? 'on' : 'off')

export class ActivitySession {
  private readonly id = crypto.randomUUID()
  private readonly api: string
  private readonly surface: ActivitySurface
  private readonly projectId: string
  private next = 0
  private lastInteraction = 0
  private pending: ActivityEvent[] = []
  private sending?: Promise<void>

  constructor(api: string, surface: ActivitySurface, projectId: string) {
    this.api = api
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
        const response = await fetch(`${this.api}/editor-activity/events`, {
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
