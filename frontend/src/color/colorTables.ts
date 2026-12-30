import type { ColorTable } from './sequenceColorLive'

/** As many requests as may run when one more of the ones that wait is sent. The server makes a table with every core of the machine. */
const AT_ONCE = 2

type Asked = { result: Promise<unknown>; start: () => void; started: boolean; waiting: number; controller: AbortController }

/**
 * What the picture, the cards of the styles and the edited video ask the server for (docs/index.html#cor-tela). The same thing is asked for once while it is on
 * its way, whoever wants it, and is given up only when nobody waits for it any more. `behind`: it can wait. Those are sent in the order they were asked, while
 * fewer than two requests run; the others, which follow the hand, are always sent at once.
 */
export class ColourRequests {
  private readonly asked = new Map<string, Asked>()
  private running = 0

  async ask<T>(key: string, make: (signal: AbortSignal) => Promise<T>, signal: AbortSignal, behind = false): Promise<T> {
    signal.throwIfAborted()
    const asked = this.asked.get(key) ?? this.enter(key, make)
    asked.waiting++
    if (behind) this.next(); else asked.start()
    return new Promise<T>((done, failed) => {
      const leave = () => {
        failed(signal.reason as Error)
        if (--asked.waiting) return
        this.forget(key, asked)
        asked.controller.abort()
      }
      signal.addEventListener('abort', leave, { once: true })
      void (asked.result as Promise<T>).then(done, failed).finally(() => signal.removeEventListener('abort', leave))
    })
  }

  private enter(key: string, make: (signal: AbortSignal) => Promise<unknown>): Asked {
    const controller = new AbortController()
    let [resolve, reject]: ((value: unknown) => void)[] = []
    const result = new Promise<unknown>((done, failed) => { [resolve, reject] = [done, failed] })
    // Of one that was given up nobody hears.
    result.catch(() => {})
    const asked: Asked = { result, started: false, waiting: 0, controller, start: () => {
      if (asked.started) return
      asked.started = true
      this.running++
      make(controller.signal).then(resolve, reject).finally(() => { this.running--; this.forget(key, asked); this.next() })
    } }
    this.asked.set(key, asked)
    return asked
  }
  /** Another one may already have the same key, asked for after this one was given up. */
  private forget(key: string, asked: Asked) { if (this.asked.get(key) === asked) this.asked.delete(key) }
  private next() { for (const asked of this.asked.values()) { if (this.running >= AT_ONCE) return; asked.start() } }
}

type Make = (text: string, clock: number, signal: AbortSignal, draft: boolean) => Promise<ColorTable[]>
export type TableKeeper = ReturnType<ColourTables['keeper']>

/**
 * The tables of one project. Each place that draws has its own keeper, with the last ones it used, so that only the part of the colour that changed is made
 * again: the conversion of a recording has 26 MB and stands still while the hand moves the rest. A table that another place keeps serves too. The same part
 * gives the same arrays, and the graphics card does not receive them twice.
 */
export class ColourTables {
  readonly requests = new ColourRequests()
  private readonly keepers = new Set<Map<string, ColorTable[]>>()
  private readonly make: Make
  constructor(make: Make) { this.make = make }

  /** `most`: how many bytes it keeps. `behind`: its requests wait for the ones of the hand. */
  keeper(most = 90 * 2 ** 20, behind = false) {
    const kept = new Map<string, ColorTable[]>()
    this.keepers.add(kept)
    const weight = () => [...kept.values()].flat().reduce((sum, { values }) => sum + values.byteLength, 0)
    const keyOf = (text: string, clock: number) => `${clock} ${text}`
    const found = (key: string) => { for (const keeper of [kept, ...this.keepers]) { const tables = keeper.get(key); if (tables) return tables } }
    const get = async (text: string, clock: number, signal: AbortSignal): Promise<ColorTable[]> => {
      const key = keyOf(text, clock)
      const tables = found(key) ?? await this.requests.ask(key, stop => this.make(text, clock, stop, false), signal, behind)
      // Last in the map: the first one is the one that nobody has used for the longest.
      kept.delete(key)
      kept.set(key, tables)
      for (const old of kept.keys()) if (kept.size > 1 && weight() > most) kept.delete(old); else break
      return tables
    }
    return {
      get, has: (text: string, clock: number) => Boolean(found(keyOf(text, clock))),
      /** A conversion with fewer points, for while its controls move. Nobody keeps it. */
      draft: (text: string, clock: number, signal: AbortSignal) => this.requests.ask(`draft ${keyOf(text, clock)}`, stop => this.make(text, clock, stop, true), signal, behind),
      clear: () => kept.clear(),
      close: () => { kept.clear(); this.keepers.delete(kept) },
    }
  }
}
