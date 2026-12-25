/**
 * The screen of a sequence in Edição (docs/index.html#formato-sequencia). The first version chooses it and the others keep it;
 * a document that says nothing is vertical. Sizes come from the shared table; the limits of each screen and what the horizontal
 * still refuses come from the API, so an option turns on here as soon as the API takes it.
 */
import { frameFormat, FRAME_FORMATS } from './frameFormats.ts'
import type { FrameFormat, FrameFormatName } from './frameFormats.ts'
import type { FinishCapabilities } from './sequenceAssembly'

/** How a picture that does not have the shape of the screen enters it (docs/index.html#original-deitado). */
export type PictureFit = { fit: string; background?: string }
export type AudioProfile = { targetLufs: number; toleranceLufs: number; maxTruePeakDbtp: number }
export type TextProfile = {
  left: number; top: number; right: number; bottom: number
  maxWidth: number; maxHeight: number; maxCharactersPerSecond: number; minFrames: number
}
/** What changes from one screen to the other. */
export type ScreenLimits = Pick<FinishCapabilities, 'video' | 'videoPresets' | 'title' | 'timedTitle' | 'textPresets'> &
  { canvasAspect: number; textLegibility: TextProfile; audioLevel: AudioProfile }
/** The `formats` block of `GET …/sequence/capabilities`. */
export type SequenceFormats = {
  names: string[]; horizontalMaxFrames: number
  /** `reasons` has the sentence of each refusal, by the name of the operation or of the review. */
  refusedInHorizontal: { operations: string[]; reviews: string[]; montage: string[]; reasons: Record<string, string> }
  screens: Record<FrameFormatName, ScreenLimits>
  original: { fits: string[]; backgrounds: string[] }
}
export type SequenceScreen = {
  format: FrameFormat
  /** By the name of the operation and by the mode of the review. */
  refused: { operations: ReadonlySet<string>; reviews: ReadonlySet<string>; reason: string; reasons: Record<string, string> }
  /** Null on the vertical, which keeps the general blocks of the capabilities, and while they are loading. */
  limits: ScreenLimits | null
  /** The answers for a picture of another shape. The vertical does not ask. */
  pictures: PictureChoice[]
  /** The longest finished video, or null where there is no limit. */
  maxExportFrames: number | null
}

export const formatUses: Record<FrameFormatName, string> = {
  vertical: 'Tela em pé: Reels, TikTok e Shorts.',
  horizontal: 'Tela deitada: vídeo longo para YouTube, computador e TV.',
}

/** The formats this API can create. One from before the choice says nothing and only makes the vertical. */
export const offeredFormats = (formats?: SequenceFormats) =>
  FRAME_FORMATS.filter(format => formats ? formats.names.includes(format.name) : format.name === frameFormat().name)

export function sequenceScreen(name?: string | null, formats?: SequenceFormats): SequenceScreen {
  const format = frameFormat(name)
  const lying = format.name === 'horizontal' ? formats : undefined
  return {
    format, maxExportFrames: lying?.horizontalMaxFrames ?? null, limits: lying?.screens.horizontal ?? null, pictures: pictureChoices(lying),
    refused: {
      operations: new Set(lying?.refusedInHorizontal.operations), reviews: new Set(lying?.refusedInHorizontal.reviews),
      reason: `Ainda não funciona no vídeo deitado (${format.width} × ${format.height})`, reasons: lying?.refusedInHorizontal.reasons ?? {},
    },
  }
}

/** The sentences of the API for these names, each one once: several operations share the same. */
export const whyRefused = ({ reason, reasons }: SequenceScreen['refused'], names: string[]) =>
  [...new Set(names.map(name => reasons[name] ?? reason + '.'))].join(' ')

export type PictureChoice = { key: string; label: string; value: PictureFit }
const pictureNames: Record<string, string> = {
  fill: 'Preencher a tela, cortando a sobra', 'fit-blur': 'Inteira, com fundo desfocado', 'fit-black': 'Inteira, com fundo preto',
}
/** Filling leaves nothing around the picture, so only the whole picture comes with a background. */
export const pictureKey = (picture?: { fit?: string; background?: string }) =>
  !picture?.fit ? '' : picture.fit === 'fill' ? 'fill' : `${picture.fit}-${picture.background}`

export const pictureChoices = (formats?: SequenceFormats): PictureChoice[] => (formats?.original.fits ?? [])
  .flatMap((fit): PictureFit[] => fit === 'fill' ? [{ fit }] : formats!.original.backgrounds.map(background => ({ fit, background })))
  .map(value => ({ key: pictureKey(value), label: pictureNames[pictureKey(value)] ?? pictureKey(value), value }))

/** Why this sequence cannot become a finished video yet, or null. */
export function tooLongToExport({ maxExportFrames }: SequenceScreen, frames: number) {
  if (maxExportFrames === null || frames <= maxExportFrames) return null
  const seconds = Math.floor(frames / 30)
  return `O vídeo deitado tem no máximo ${maxExportFrames / 30 / 60} minutos, e este tem ${Math.floor(seconds / 60)} min ${seconds % 60} s. Corte a sequência antes.`
}

/** Where a caption rests when nobody chose: what the render uses. */
export const restingCaption = ({ width, captionArea }: FrameFormat) =>
  captionArea ? { x: width / 2, y: captionArea.bottom } : { x: 540, y: 1500 }

/** The finishing limits and starting positions of this screen. The general block of the capabilities is the one of the vertical. */
export function finishingOn({ limits }: SequenceScreen, finishing: FinishCapabilities): FinishCapabilities {
  if (!limits) return finishing
  // A block this screen does not have yet stays the general one: what needs it is still refused.
  const { canvasAspect, ...own } = limits
  return { ...finishing, ...own, framing: { ...finishing.framing, canvasAspect } }
}

/** Shapes of the cutout offered by name. The first one fills the screen and the second takes half of it. */
export const framingAspects = ({ name }: FrameFormat) => name === 'vertical'
  ? [{ key: 'full', label: 'Tela inteira (9:16)', value: 9 / 16 }, { key: 'half', label: 'Meia tela (9:8)', value: 9 / 8 },
    { key: 'wide', label: 'Quadro largo (16:9)', value: 16 / 9 }]
  : [{ key: 'full', label: 'Tela inteira (16:9)', value: 16 / 9 }, { key: 'half', label: 'Meia tela (8:9)', value: 8 / 9 },
    { key: 'tall', label: 'Quadro em pé (9:16)', value: 9 / 16 }]

/** Width of a board the API makes with `count` frames in a row: each one at a quarter of its size, 4 px between them. */
export const boardWidth = ({ width }: FrameFormat, count: number) => 4 + count * (width / 4 + 4)
