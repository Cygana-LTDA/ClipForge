import type { Track, VerticalAdDetail, VerticalAdMusicJob, VerticalAdTake } from './verticalAdsApi'

// Only type imports here: frontend/tests runs this file directly in Node, without the bundler.

export const baseName = (path: string) => path.split(/[\\/]/).pop() ?? ''

/**
 * The build refuses a mix whose track drop (`dropAt`, seconds into the track) is earlier than the anchor's time in the
 * delivered video (`drop_before_anchor`): the track starts at anchor − dropAt, so that must not be negative. The safest
 * take-start anchor is the latest take whose `out` still fits; returns '' when no take qualifies or times are unknown.
 */
export function suggestedAnchor(takes: VerticalAdTake[], dropAt: number | null | undefined) {
  if (dropAt == null || !Number.isFinite(dropAt)) return ''
  const fitting = takes.filter(take => take.out != null && take.out <= dropAt)
  if (!fitting.length) return ''
  return fitting.reduce((best, take) => (take.out ?? 0) > (best.out ?? 0) ? take : best).id
}

/** Who receives the drop when the request names no anchor: the order of `music.py`, checked again by the API. */
export function defaultAnchor(ad: Pick<VerticalAdDetail, 'music' | 'takes'>, track: Track | undefined) {
  if (ad.music?.dropOn) return { anchor: ad.music.dropOn, source: 'edit' }
  if (track?.dropOn) return { anchor: track.dropOn, source: 'track' }
  return { anchor: ad.takes.at(-1)?.id ?? '', source: 'last-take' }
}

const anchorSources: Record<string, string> = {
  request: 'escolhida neste pedido', edit: 'definida no edit', track: 'a da própria faixa', 'last-take': 'início do último trecho',
}
export const anchorSourceLabel = (source: string | undefined) => anchorSources[source ?? ''] ?? ''

/** What a queued job waits for. The remixes run one at a time, so a job may wait for an earlier one without reaching the machine's queue. */
export function queueNote(job: VerticalAdMusicJob, jobs: VerticalAdMusicJob[]) {
  if (job.status !== 'queued') return ''
  if (job.waitReason) return job.waitReason
  const ahead = jobs.some(other => other.id !== job.id && (other.status === 'running'
    || (other.status === 'queued' && (other.createdAt ?? '') < (job.createdAt ?? ''))))
  return ahead ? 'Esperando a trilha anterior terminar.' : ''
}

export function suggestedName(ad: VerticalAdDetail, jobs: VerticalAdMusicJob[]) {
  // Failed and cancelled jobs leave no file behind, so their numbers can be reused.
  const kept = jobs.filter(job => job.status !== 'failed' && job.status !== 'cancelled')
  const names = [ad.output.path, ...kept.flatMap(job => [job.outputName, job.outputPath])].filter((name): name is string => !!name).map(baseName)
  const numbers = names.map(name => /^(\d{3}) - /.exec(name)?.[1]).filter((value): value is string => !!value).map(Number)
  const next = String((numbers.length ? Math.max(...numbers) : 0) + 1).padStart(3, '0')
  const title = /^\d{3} - (.+)\.mp4$/i.exec(baseName(ad.output.path ?? ''))?.[1] ?? ad.title.replace(/^\d{3} - /, '')
  return `${next} - ${title}.mp4`
}
