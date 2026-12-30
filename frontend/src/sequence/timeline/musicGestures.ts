import type { MusicBed } from '../../audio/sequence/sequenceMusic'
import { projectOperations } from '../base/projectOperations.ts'
import type { Operation, SequenceDocument } from '../base/sequenceAssembly'
import type { Edge, Subject } from './gestures'
import { videoEnds, videoStarts } from './places.ts'

/** The place of the music and the part of its file that is heard there (docs/index.html#gestos-linha-do-tempo). */
type Music = Subject & { kind: 'music' }

/** Samples of the file in a frame of the version. */
const frameSamples = 1600
/** The contract asks for this much of the file, a second, before it repeats. */
const leastTurn = 48_000
const enteringAt = (music: MusicBed) => Math.round(music.fromSeconds * 48_000)

export function musicLimits(document: SequenceDocument, { start, end, samples }: Music, edge: Edge): [number, number] {
  const music = document.assembly!.music!
  if (samples === undefined) return edge === 'start' ? [start, start] : [end, end]
  return edge === 'start' ? [Math.max(0, start - Math.floor(enteringAt(music) / frameSamples)), end - 1]
    : [start + 1, Math.max(end, music.loop ? document.durationFrames : Math.min(document.durationFrames, start + Math.floor((samples - enteringAt(music)) / frameSamples)))]
}

/** Why an edge stops at `frame`, as in `edgeStop` (gestures.ts). */
export function musicStop(document: SequenceDocument, { samples }: Music, edge: Edge, frame: number, out: boolean) {
  if (samples === undefined) return 'Não deu para ler o tamanho do arquivo da música. Recarregue a página e tente de novo.'
  if (!out) return 'Não sobraria nada da música.'
  if (edge === 'start') return frame === 0 ? videoStarts : 'O arquivo da música começa aqui. Para ela começar antes no vídeo, arraste pelo meio.'
  return frame === document.durationFrames ? videoEnds : 'O arquivo da música acaba aqui. Para ir além, marque «Repetir a música se ela acabar antes» em «Música de fundo».'
}

/** The music in another stretch of the video. Its entrance and exit get shorter when they do not fit. */
function within(music: MusicBed, startFrame: number, endFrame: number): MusicBed {
  const length = endFrame - startFrame
  const fadeInFrames = Math.min(length, music.fadeInFrames)
  return { ...music, startFrame, endFrame, fadeInFrames, fadeOutFrames: Math.min(length - fadeInFrames, music.fadeOutFrames) }
}

/**
 * Where in the file the music enters when it begins at another frame and what is heard stays where it was. One that repeats is still in one of its
 * turns. `skips`: too little is left of that turn for the contract, so the music enters where it always did, and is heard at another time.
 */
function enteringFrom(music: MusicBed, samples: number, startFrame: number) {
  const first = enteringAt(music), turn = samples - first
  const passed = (startFrame - music.startFrame) * frameSamples
  const at = first + (passed < turn ? passed : passed % turn)
  const skips = Boolean(music.loop) && samples - at < leastTurn
  return { at: skips ? first : at, skips }
}

/** The contract keeps one point, where the music enters and where it comes back to. When what is heard changes because of that, the person has to know. */
export function musicWarning({ assembly }: SequenceDocument, { samples }: Music, startFrame: number) {
  const music = assembly!.music!
  const { at, skips } = enteringFrom(music, samples!, startFrame)
  if (skips) return 'Faltava menos de 1 segundo para a música repetir, e ela agora começa do ponto de entrada. O que se ouve mudou de lugar: escute.'
  return music.loop && at !== enteringAt(music) && (music.endFrame - startFrame) * frameSamples > samples! - at ? 'Quando a música repete, ela agora volta para este ponto, e não para o de antes. Escute a repetição.' : ''
}

/** `edge`: only that one moved. With the start, the point where the file enters goes along. */
export function putMusic({ assembly }: SequenceDocument, { samples }: Music, startFrame: number, endFrame: number, edge?: Edge): Operation {
  const music = assembly!.music!
  // Five decimals tell every sample of the file apart, and are still a number that the panel can show.
  const fromSeconds = edge === 'start' ? Math.round(enteringFrom(music, samples!, startFrame).at / 48_000 * 1e5) / 1e5 : music.fromSeconds
  return { op: 'put-music', ...within(music, startFrame, endFrame), fromSeconds }
}

/**
 * The music gets shorter with the video, in the same version, and keeps everything else. The one that goes to the end is shortened by the server,
 * but only here do its entrance and exit fit in what is left. Music that would only begin after the end leaves.
 */
export function withMusic<T extends { name: string; steps: Operation[] }>(document: SequenceDocument, gesture: T): T {
  const { name, steps } = gesture
  const music = document.assembly?.music
  const end = projectOperations(document, steps).durationFrames
  if (!music || music.endFrame <= end || steps.some(step => step.op === 'put-music' || step.op === 'delete-music')) return gesture
  if (music.startFrame >= end) return { ...gesture, name: `${name} · a música saiu junto`, steps: [...steps, { op: 'delete-music' }] }
  const shorter = within(music, music.startFrame, end)
  if (music.endFrame === document.durationFrames && shorter.fadeInFrames === music.fadeInFrames && shorter.fadeOutFrames === music.fadeOutFrames) return gesture
  return { ...gesture, steps: [...steps, { op: 'put-music', ...shorter }] }
}
