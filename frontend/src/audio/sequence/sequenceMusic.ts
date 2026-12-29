import type { Operation, SequenceDocument } from '../../sequence/base/sequenceAssembly'

/** Music under the sequence (docs/index.html#musica-sequencia). `duckDb` is how much it goes down under speech; without it, nothing. */
export type MusicBed = {
  assetId: string; startFrame: number; endFrame: number; fromSeconds: number; gainDb: number
  fadeInFrames: number; fadeOutFrames: number; duckDb?: number; loop?: boolean
}
export type MusicOperation = ({ op: 'put-music' } & MusicBed) | { op: 'delete-music' }
export type MusicAsset = {
  id: string
  media: { sha256: string; extension: string; bytes: number; samples: number; loudnessLufs: number | null }
  credit: { title: string; creator: string; license: string; authorization: string; accessedAt: string; restrictions: string | null
    sourceUrl: string | null; licenseUrl: string | null; reviewFlags: string[] }
}
export type MusicCapabilities = { minGainDb: number; maxGainDb: number; minDuckDb: number; maxDuckDb: number; formats: string[] }

export const musicTrackId = 'music:bed'
const fps = 30
/** What the form shows before anyone changes it. The reduction stays off; turning it on offers the depth the user approved by ear. */
export const musicStart = { gainDb: -6, duckDb: 12, fadeInSeconds: .5, fadeOutSeconds: 1.5 }

const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
export const musicSeconds = (seconds: number) => `${number.format(seconds)} s`
export const assetSeconds = (asset: MusicAsset) => asset.media.samples / 48_000
/** Three decimals tell every frame of 30 fps apart, so a time goes to the form and back to the same frame. */
export const secondsOf = (frame: number) => Math.round(frame / fps * 1000) / 1000
export const framesOf = (seconds: number) => Math.round(seconds * fps)
const decibels = (value: number) => `${value > 0 ? '+' : ''}${number.format(value).replace('-', '−')} dB`

/** The music the next operation starts from: what the batch already asks for, or what the document has. */
export function currentMusic(document: SequenceDocument, batch: Operation[]): MusicBed | undefined {
  return batch.reduce<MusicBed | undefined>((music, operation) => {
    if (operation.op === 'delete-music') return undefined
    if (operation.op !== 'put-music') return music
    const { op: _, ...placed } = operation
    return placed
  }, document.assembly?.music)
}

export function readMusic(data: FormData): MusicOperation {
  const value = (name: string) => Number(data.get(name))
  return {
    op: 'put-music', assetId: String(data.get('assetId') ?? ''),
    startFrame: framesOf(value('start')), endFrame: framesOf(value('end')), fromSeconds: value('from'), gainDb: value('gain'),
    fadeInFrames: framesOf(value('fadeIn')), fadeOutFrames: framesOf(value('fadeOut')),
    ...(data.has('duck') && { duckDb: value('duckDb') }), ...(data.has('loop') && { loop: true }),
  }
}

/** What makes the music impossible to place, in words, or an empty text. The API checks everything again. */
export function musicProblem(music: MusicBed, trackSeconds: number, duration: number): string {
  if (music.startFrame < 0 || music.endFrame > duration || music.endFrame <= music.startFrame)
    return `Escolha um fim depois do início, dentro do vídeo de ${musicSeconds(secondsOf(duration))}.`
  if (music.fromSeconds >= trackSeconds) return `O ponto de entrada precisa estar dentro da música, que tem ${musicSeconds(trackSeconds)}.`
  if (music.fadeInFrames + music.fadeOutFrames > music.endFrame - music.startFrame)
    return 'A entrada e a saída suaves precisam caber juntas no trecho da música.'
  const missing = (music.endFrame - music.startFrame) / fps - (trackSeconds - music.fromSeconds)
  if (music.loop) return trackSeconds - music.fromSeconds < 1 ? 'Para repetir, a música precisa ter pelo menos 1 segundo depois do ponto de entrada.' : ''
  return missing > .0005 ? `A música acaba antes: faltam ${musicSeconds(Math.ceil(missing * 10 - 1e-6) / 10)}. Encurte o trecho, escolha outro ponto de entrada ou marque para repetir.` : ''
}

/**
 * The segments heard under the music without a transcript. The reduction follows the words, never the volume of the sound, so the API
 * refuses it while there is one of these. `batch` counts the word captions already asked for, which are what gives a segment its words.
 */
export function withoutWords(document: SequenceDocument, music: Pick<MusicBed, 'startFrame' | 'endFrame'>, batch: Operation[]) {
  const captioned = new Set(batch.flatMap(operation => operation.op === 'word-captions' ? [operation.segmentId] : []))
  const muted = new Set(document.assembly?.tracks.filter(track => track.mix?.muted).map(track => track.id))
  if (!document.source.streams.some(stream => stream.kind === 'audio')) return []
  return document.segments.filter(segment => {
    const entry = document.assembly?.segments.find(candidate => candidate.input.id === segment.id)
    const heard = entry ? entry.audio !== null && !muted.has(entry.audio.trackId) : true
    return heard && !segment.transcript && !captioned.has(segment.id) && segment.startFrame < music.endFrame && segment.endFrame > music.startFrame
  })
}

export const describeMusic = (music: MusicBed) => [`volume ${decibels(music.gainDb)}`,
  music.duckDb ? `baixa ${number.format(music.duckDb)} dB na fala` : 'sem baixar na fala', ...(music.loop ? ['repete'] : [])].join(' · ')

/** What an operation does to the music, for the list of the batch. */
export const musicNote = (operation: Operation) => operation.op !== 'put-music' ? ''
  : ` · de ${musicSeconds(secondsOf(operation.startFrame))} a ${musicSeconds(secondsOf(operation.endFrame))} · ${describeMusic(operation)}`
