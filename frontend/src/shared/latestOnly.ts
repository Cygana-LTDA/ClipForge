/**
 * The last request always wins. One runs at a time: while it runs, only the newest of the ones that came later is kept, and the others are never sent.
 * The one that runs is let to finish, so that the picture moves along with the finger, unless it takes longer than `patience`, in ms: then it is cancelled.
 * Patience has to be longer than an ordinary answer, or a drag that never stops would cancel them all and show nothing.
 */
export function latestOnly<T, R>(run: (input: T, signal: AbortSignal) => Promise<R>, answer: { done: (result: R, input: T) => void; failed: (error: unknown, input: T) => void },
  patience = 1000) {
  let running: AbortController | null = null
  let waiting: { input: T } | null = null
  let impatience: ReturnType<typeof setTimeout> | undefined
  function start(input: T) {
    const controller = new AbortController()
    running = controller
    const finish = (report: () => void) => {
      if (running !== controller) return
      running = null
      clearTimeout(impatience)
      const next = waiting
      waiting = null
      // The older picture is shown before the next request, or a slow machine would show nothing while the finger moves.
      report()
      if (next && !running) start(next.input)
    }
    run(input, controller.signal).then(result => finish(() => answer.done(result, input)), (error: unknown) => finish(() => {
      if (!controller.signal.aborted) answer.failed(error, input)
    }))
  }
  function cancel() {
    waiting = null
    clearTimeout(impatience)
    const old = running
    running = null
    old?.abort()
  }
  return {
    ask(input: T) {
      if (!running) { start(input); return }
      const first = !waiting
      waiting = { input }
      if (!first) return
      const old = running
      impatience = setTimeout(() => {
        const next = waiting
        if (running !== old || !next) return
        cancel()
        start(next.input)
      }, patience)
    },
    /** Nothing that was asked before arrives any more. */
    cancel,
  }
}
