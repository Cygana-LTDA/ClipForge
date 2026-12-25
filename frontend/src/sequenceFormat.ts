/**
 * The screen of a sequence in Edição (docs/index.html#formato-sequencia). The first version chooses it and the others keep it;
 * a document that says nothing is vertical. Sizes come from the shared table, and what the horizontal still refuses comes from
 * the API, so an option turns on here as soon as the API takes it.
 */
import { frameFormat, FRAME_FORMATS } from './frameFormats.ts'
import type { FrameFormat, FrameFormatName } from './frameFormats.ts'
import type { FinishCapabilities, FinishParameter } from './sequenceAssembly'

/** The `formats` block of `GET …/sequence/capabilities`. */
export type SequenceFormats = {
  names: string[]; horizontalMaxFrames: number
  refusedInHorizontal: { operations: string[]; reviews: string[]; montage: string[] }
}
export type SequenceScreen = {
  format: FrameFormat
  /** By the name of the operation and by the mode of the review. */
  refused: { operations: ReadonlySet<string>; reviews: ReadonlySet<string>; reason: string }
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
    format, maxExportFrames: lying?.horizontalMaxFrames ?? null,
    refused: {
      operations: new Set(lying?.refusedInHorizontal.operations), reviews: new Set(lying?.refusedInHorizontal.reviews),
      reason: `Ainda não funciona no vídeo deitado (${format.width} × ${format.height})`,
    },
  }
}

/** Why this sequence cannot become a finished video yet, or null. */
export function tooLongToExport({ maxExportFrames }: SequenceScreen, frames: number) {
  if (maxExportFrames === null || frames <= maxExportFrames) return null
  const seconds = Math.floor(frames / 30)
  return `O vídeo deitado tem no máximo ${maxExportFrames / 30 / 60} minutos, e este tem ${Math.floor(seconds / 60)} min ${seconds % 60} s. Corte a sequência antes.`
}

/** Where a caption rests, and its size, when nobody chose: what the render uses. */
export const restingCaption = ({ width, captionArea }: FrameFormat) =>
  captionArea ? { x: width / 2, y: captionArea.bottom, size: 56 } : { x: 540, y: 1500, size: 64 }

/**
 * The finishing limits and starting positions on this screen. The capabilities only bring those of the vertical; the others
 * repeat `SequenceGeometry.Landscape` in Core, which is what the API validates with.
 */
export function finishingOn(format: FrameFormat, finishing: FinishCapabilities): FinishCapabilities {
  if (format.name === 'vertical') return finishing
  const { width, height } = format
  const place = (table: Record<string, FinishParameter>, x: [number, number, number], y: [number, number, number]) => ({
    ...table, x: { ...table.x, default: x[0], min: x[1], max: x[2] }, y: { ...table.y, default: y[0], min: y[1], max: y[2] },
  })
  const [middle, titleY] = [width / 2, 200]
  return {
    ...finishing,
    video: place(finishing.video, [0, -width, width], [0, -height, height]),
    title: place(finishing.title, [middle, 0, width], [titleY, 0, height]),
    timedTitle: place(finishing.timedTitle, [middle, -width, 2 * width], [titleY, -height, 2 * height]),
    textPresets: {
      ...finishing.textPresets,
      'clean-caption': { ...finishing.textPresets['clean-caption'], ...restingCaption(format) },
      'safe-title': { ...finishing.textPresets['safe-title'], size: 76, x: middle, y: titleY },
    },
    framing: { ...finishing.framing, canvasAspect: width / height },
  }
}

/** Shapes of the cutout offered by name. The first one fills the screen and the second takes half of it. */
export const framingAspects = ({ name }: FrameFormat) => name === 'vertical'
  ? [{ key: 'full', label: 'Tela inteira (9:16)', value: 9 / 16 }, { key: 'half', label: 'Meia tela (9:8)', value: 9 / 8 },
    { key: 'wide', label: 'Quadro largo (16:9)', value: 16 / 9 }]
  : [{ key: 'full', label: 'Tela inteira (16:9)', value: 16 / 9 }, { key: 'half', label: 'Meia tela (8:9)', value: 8 / 9 },
    { key: 'tall', label: 'Quadro em pé (9:16)', value: 9 / 16 }]

/** Width of a board the API makes with `count` frames in a row: each one at a quarter of its size, 4 px between them. */
export const boardWidth = ({ width }: FrameFormat, count: number) => 4 + count * (width / 4 + 4)
