/**
 * The frames of an animation made to go over the video. Its file is a queue of PNG pictures with transparency inside a MOV, which no browser plays: the
 * table of the file says where each picture is, and only the ones near the line are fetched.
 */
type Table = { offset: number; size: number }[]

const text = (view: DataView, at: number) => String.fromCharCode(...[0, 1, 2, 3].map(index => view.getUint8(at + index)))
/** The parts of a stretch of the file, by name. */
function boxes(view: DataView, from: number, to: number): { name: string; from: number; to: number }[] {
  const found: { name: string; from: number; to: number }[] = []
  for (let at = from; at + 8 <= to;) {
    const short = view.getUint32(at)
    const head = short === 1 ? 16 : 8
    const size = short === 1 ? Number(view.getBigUint64(at + 8)) : short || to - at
    if (size < head) break
    found.push({ name: text(view, at + 4), from: at + head, to: Math.min(to, at + size) })
    at += size
  }
  return found
}

/** Where each picture is in the file, from its `moov`. Null when the first stream with pictures is not of PNG. */
export function pictureTable(moov: ArrayBuffer): Table | null {
  const view = new DataView(moov)
  const inside = (from: { from: number; to: number } | undefined, name: string) => from && boxes(view, from.from, from.to).find(box => box.name === name)
  for (const trak of boxes(view, 0, view.byteLength).filter(box => box.name === 'trak')) {
    const table = inside(inside(inside(trak, 'mdia'), 'minf'), 'stbl')
    const [kinds, sizes, chunks, places, long] = ['stsd', 'stsz', 'stsc', 'stco', 'co64'].map(name => inside(table, name))
    if (!kinds || text(view, kinds.from + 12) !== 'png ' || !sizes || !chunks || !(places ?? long)) continue
    const [same, count] = [view.getUint32(sizes.from + 4), view.getUint32(sizes.from + 8)]
    const runs = Array.from({ length: view.getUint32(chunks.from + 4) }, (_, index) => ({ first: view.getUint32(chunks.from + 8 + 12 * index), each: view.getUint32(chunks.from + 12 + 12 * index) }))
    const result: Table = []
    const at = (places ?? long)!.from
    for (let chunk = 1; chunk <= view.getUint32(at + 4) && result.length < count; chunk++) {
      let offset = places ? view.getUint32(at + 4 + 4 * chunk) : Number(view.getBigUint64(at + 8 * chunk))
      const { each } = runs.findLast(run => run.first <= chunk)!
      for (let picture = 0; picture < each && result.length < count; picture++) {
        const size = same || view.getUint32(sizes.from + 12 + 4 * result.length)
        result.push({ offset, size })
        offset += size
      }
    }
    return result
  }
  return null
}

const ahead = 10, kept = 30
export class Film {
  private readonly url: string
  private readonly changed: () => void
  private readonly lost: () => void
  private readonly table: Promise<Table | null>
  private readonly frames = new Map<number, ImageBitmap | null>()
  private readonly gone = new AbortController()
  /** The file could not be read, and only the exact preview shows it. */
  failed = false
  /** The server did not answer, and the film has to be opened again. */
  away = false

  /** `lost`: the server did not answer. */
  constructor(url: string, changed: () => void, lost: () => void) {
    this.url = url
    this.changed = changed
    this.lost = lost
    this.table = this.open().catch((reason: Error) => { this.miss(reason); return null })
    void this.table.then(table => { if (!table && !this.away && !this.gone.signal.aborted) { this.failed = true; changed() } })
  }

  /** `fetch` only says that there was no answer by the kind of its error. */
  private miss(reason: Error) { if (reason instanceof TypeError && !this.gone.signal.aborted) { this.away = true; this.lost() } }

  private async read(from: number, size: number): Promise<ArrayBuffer> {
    const response = await fetch(this.url, { headers: { Range: `bytes=${from}-${from + size - 1}` }, signal: this.gone.signal })
    if (response.status !== 206) throw new Error('O arquivo da animação não abriu.')
    return response.arrayBuffer()
  }

  private async open(): Promise<Table | null> {
    for (let at = 0; ;) {
      const head = new DataView(await this.read(at, 16))
      const [short, name] = [head.getUint32(0), text(head, 4)]
      const size = short === 1 ? Number(head.getBigUint64(8)) : short
      const own = short === 1 ? 16 : 8
      if (name === 'moov') return pictureTable(await this.read(at + own, size - own))
      if (size < own) return null
      at += size
    }
  }

  /** The picture of a frame, or the nearest before it that already arrived. It also asks for the next ones. */
  at(frame: number, playing: boolean): ImageBitmap | undefined {
    for (let next = frame; next <= frame + (playing ? ahead : 1); next++) if (!this.frames.has(next)) void this.fetch(next)
    for (let near = frame; near > frame - 4; near--) { const found = this.frames.get(near); if (found) return found }
  }
  has(frame: number) { return this.failed || Boolean(this.frames.get(frame)) }

  private async fetch(frame: number) {
    this.frames.set(frame, null)
    try {
      const place = (await this.table)?.[frame]
      if (!place) return
      const image = await createImageBitmap(new Blob([await this.read(place.offset, place.size)], { type: 'image/png' }))
      if (this.gone.signal.aborted) { image.close(); return }
      this.frames.set(frame, image)
      for (const old of [...this.frames.keys()].sort((a, b) => Math.abs(b - frame) - Math.abs(a - frame)).slice(0, Math.max(0, this.frames.size - kept))) { this.frames.get(old)?.close(); this.frames.delete(old) }
      this.changed()
    } catch (reason) { this.frames.delete(frame); this.miss(reason as Error) }
  }

  close() {
    this.gone.abort()
    for (const image of this.frames.values()) image?.close()
    this.frames.clear()
  }
}
