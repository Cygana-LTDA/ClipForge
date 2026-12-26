/** One colour table of the server: `size` points on each side, three 32-bit floats a point, red changing fastest (docs/index.html#api-cor). */
export type ColorTable = { size: number; values: Float32Array }

/** More than one table are applied in a row. Today the API sends one. */
export function readTables(header: string | null, bytes: ArrayBuffer): ColorTable[] {
  const sizes = (header ?? '').split(',').map(Number)
  if (!sizes.length || sizes.some(size => !Number.isInteger(size) || size < 2)) throw new Error('O servidor não disse o tamanho da tabela de cor.')
  let at = 0
  const tables = sizes.map(size => {
    const count = 3 * size ** 3
    if (at + 4 * count > bytes.byteLength) throw new Error('A tabela de cor chegou incompleta.')
    const values = new Float32Array(bytes, at, count)
    at += 4 * count
    return { size, values }
  })
  if (at !== bytes.byteLength) throw new Error('A tabela de cor chegou com um tamanho diferente do anunciado.')
  return tables
}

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
