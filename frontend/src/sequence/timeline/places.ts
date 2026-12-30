/** What the gestures of every kind of item say and count the same (gestures.ts). */
export const still = 'Está no mesmo lugar.'
export const videoEnds = 'O vídeo termina aqui.', videoStarts = 'O vídeo começa aqui.'
export const short = (text: string) => { const line = text.replace(/\s+/g, ' ').trim(); return line.length > 32 ? `${line.slice(0, 31).trimEnd()}…` : line }

/** Where something of `length` frames fits, among others that it cannot be over: the free place nearest to `to`, starting from `first` to `last`. */
export function nearestFree(to: number, length: number, others: { start: number; end: number }[], last: number, first = 0) {
  const inOrder = [...others].sort((a, b) => a.start - b.start)
  const places = [first, ...inOrder.map(item => item.end)].map((from, index) => [Math.max(first, from), Math.min(last, (inOrder[index]?.start ?? Infinity) - length)] as const).filter(([from, until]) => until >= from)
  const near = places.map(([from, until]) => Math.min(until, Math.max(from, to)))
  return near.length ? near.reduce((best, now) => Math.abs(now - to) < Math.abs(best - to) ? now : best) : null
}
