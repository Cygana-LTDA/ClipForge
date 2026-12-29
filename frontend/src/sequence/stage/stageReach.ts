/**
 * Whether a file of the server can be read now. An element of the page only says that it could not play it, with the same words for a file that this browser
 * does not know and for a server that did not answer, and only one of the two comes back.
 */
export async function reach(url: string): Promise<'there' | 'gone' | 'away'> {
  try {
    const { ok, status, body } = await fetch(url, { headers: { Range: 'bytes=0-0' }, cache: 'no-store', signal: AbortSignal.timeout(5000) })
    void body?.cancel()
    return ok ? 'there' : status >= 500 ? 'away' : 'gone'
  } catch { return 'away' }
}

/** Asks from time to time whether what went away is back, and says so once. `reached`: one question. */
export class Comeback {
  private timer: ReturnType<typeof setTimeout> | undefined
  private away = false
  private readonly reached: () => Promise<boolean>
  private readonly back: () => void
  private readonly every: number

  constructor(reached: () => Promise<boolean>, back: () => void, every = 3000) {
    this.reached = reached
    this.back = back
    this.every = every
  }

  lose() {
    if (this.away) return
    this.away = true
    this.ask()
  }
  private ask() {
    this.timer = setTimeout(async () => {
      const found = await this.reached()
      if (!this.away) return
      if (found) { this.stop(); this.back() } else this.ask()
    }, this.every)
  }
  stop() { this.away = false; clearTimeout(this.timer) }
}
