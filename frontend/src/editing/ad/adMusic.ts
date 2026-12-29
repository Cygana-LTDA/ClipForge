import type { Track, VerticalAdDetail, VerticalAdMusicJob, VerticalAdTake } from './adApi'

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
  request: 'o que você escolheu', edit: 'o do plano do anúncio', track: 'o da própria música', 'last-take': 'o começo do último trecho',
}
export const anchorSourceLabel = (source: string | undefined) => anchorSources[source ?? ''] ?? ''

/** What a queued job waits for. The remixes run one at a time, so a job may wait for an earlier one without reaching the machine's queue. */
export function queueNote(job: VerticalAdMusicJob, jobs: VerticalAdMusicJob[]) {
  if (job.status !== 'queued') return ''
  if (job.waitReason) return job.waitReason
  const ahead = jobs.some(other => other.id !== job.id && (other.status === 'running'
    || (other.status === 'queued' && (other.createdAt ?? '') < (job.createdAt ?? ''))))
  return ahead ? 'Esperando a versão anterior terminar.' : ''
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

const NAME_PATTERN = /^\d{3} - [^\\/:*?"<>|]*[^\\/:*?"<>|\s.]\.mp4$/i
export const NAME_LIMIT = 150
export const isVideoName = (name: string) => NAME_PATTERN.test(name) && name.length <= NAME_LIMIT

type AnchorGroup = { take: string; options: { value: string; label: string }[] }

/** Anchors follow the edit.json syntax: `R1` (take start), `R1:word`, `R1:word#2` (2nd occurrence) and `end`. */
export function anchorGroups(takes: VerticalAdTake[]): AnchorGroup[] {
  return takes.map(take => {
    const seen = new Map<string, number>()
    const words = (take.text ?? '').replace(/\|/g, ' ').split(/\s+/).filter(Boolean).flatMap(raw => {
      const word = raw.replace(/[^\p{L}\p{N}]/gu, '')
      if (!word) return []
      const count = (seen.get(word.toLocaleLowerCase('pt-BR')) ?? 0) + 1
      seen.set(word.toLocaleLowerCase('pt-BR'), count)
      return [{ value: `${take.id}:${word}${count > 1 ? `#${count}` : ''}`, label: `na palavra «${word}»${count > 1 ? `, ${count}ª vez` : ''} (${take.id}${raw.startsWith('*') ? ', em destaque' : ''})` }]
    })
    return { take: take.id, options: [{ value: take.id, label: `no começo do trecho ${take.id}` }, ...words] }
  })
}

/** An anchor in words: the ones of the list, and any other as it is written. */
export const anchorName = (anchor: string, groups: AnchorGroup[]) =>
  anchor === 'end' ? 'quando entra a tela final' : groups.flatMap(group => group.options).find(option => option.value === anchor)?.label ?? anchor

/** The API's `applicable` also checks that the note and the audio file exist; without it only the note is known. */
export function trackBlocker(track: Track) {
  if (!track.licenseNote) return 'Sem nota de licença'
  if (track.licenseNoteExists === false) return 'A nota de licença não foi encontrada'
  if (track.fileExists === false) return 'O arquivo da música não foi encontrado'
  if (track.applicable === false) return 'Não pode ser usada'
  return null
}
