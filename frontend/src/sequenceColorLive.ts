import type { StageMask, StageStep, StageTable } from './sequenceColorStage'

/** One colour table of the server: `size` points on each side, three 32-bit floats a point, red changing fastest (docs/index.html#api-cor). */
/** `effects`: what the server says that no table takes, as the halation. It is on the first one of an answer. */
export type ColorTable = { size: number; values: Float32Array; effects?: string[]; steps?: ColorSteps }
/** How the tables of an answer join when some mask has a place in the picture. It is on the first one. */
export type ColorSteps = { base: number; steps: { tables: number; fromBase: boolean; layer?: string | null; strength: number }[] }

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
 * Keeps the last tables, so that only the part of the colour that changed is made again: the conversion of a recording has 26 MB and stands still while
 * the hand moves the rest. The same part gives the same arrays, and the graphics card does not receive them twice.
 */
export function tableKeeper(make: (text: string, clock: number, signal: AbortSignal) => Promise<ColorTable[]>, most = 90 * 2 ** 20) {
  const kept = new Map<string, ColorTable[]>()
  const weight = () => [...kept.values()].flat().reduce((sum, { values }) => sum + values.byteLength, 0)
  const keyOf = (text: string, clock: number) => `${clock} ${text}`
  const has = (text: string, clock: number) => kept.has(keyOf(text, clock))
  const get = async (text: string, clock: number, signal: AbortSignal): Promise<ColorTable[]> => {
    const key = keyOf(text, clock)
    const tables = kept.get(key) ?? await make(text, clock, signal)
    // Last in the map: the first one is the one that nobody has used for the longest.
    kept.delete(key)
    kept.set(key, tables)
    for (const old of kept.keys()) if (kept.size > 1 && weight() > most) kept.delete(old); else break
    return tables
  }
  return { get, has }
}

/** The tables of one answer as the stage draws them. A mask that is null leaves its layer out: it has no picture yet, or not of this frame. */
export function stepsOf(tables: ColorTable[], masks: ReadonlyMap<string, StageMask | null>): (StageTable | StageStep)[] {
  const plan = tables[0]?.steps
  if (!plan) return tables
  let at = 0
  return plan.steps.map(({ tables: count, fromBase, layer, strength }, index) => {
    const own = tables.slice(at, at += count)
    const keeps = index === plan.base
    if (!layer) return { tables: own, fromBase, keeps, ...(strength !== 1 && { strength }) }
    const mask = masks.get(layer)
    return mask ? { tables: own, fromBase, keeps, strength, mask } : { tables: [], keeps }
  })
}

/** The last answers of something slow, by what makes them different. */
export function lastOnes<R>(most: number) {
  const kept = new Map<string, R>()
  return async (key: string, make: () => Promise<R>): Promise<R> => {
    const found = kept.get(key) ?? await make()
    kept.delete(key)
    kept.set(key, found)
    for (const old of kept.keys()) if (kept.size > most) kept.delete(old); else break
    return found
  }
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

/**
 * For what is slow to make whole: first a draft that follows the hand and, when nothing newer comes for `rest` ms, the whole one. A new request cancels a
 * whole one that is running, and an old whole one never comes after a newer draft.
 */
export function draftFirst<T, R>(run: (input: T, whole: boolean, signal: AbortSignal) => Promise<{ result: R; draft: boolean }>,
  answer: { done: (result: R, input: T, state: { draft: boolean; whole: boolean }) => void; failed: (error: unknown, input: T) => void }, rest = 120) {
  type Ask = { input: T; whole: boolean }
  let newest: Ask | null = null
  let timer: ReturnType<typeof setTimeout> | undefined
  const live = latestOnly<Ask, { result: R; draft: boolean }>(({ input, whole }, signal) => run(input, whole, signal), {
    done: ({ result, draft }, ask) => {
      if (draft && ask === newest) timer = setTimeout(() => { newest = { input: ask.input, whole: true }; live.ask(newest) }, rest)
      answer.done(result, ask.input, { draft, whole: ask.whole })
    },
    failed: (error, ask) => answer.failed(error, ask.input),
  })
  return {
    ask(input: T) {
      clearTimeout(timer)
      if (newest?.whole) live.cancel()
      newest = { input, whole: false }
      live.ask(newest)
    },
    cancel() { clearTimeout(timer); newest = null; live.cancel() },
  }
}
