import type { ClipAppearance } from '../shared/projectMedia'

/** `wordTimes`: the text was changed and each word keeps the time it was spoken at. Cues saved without it render as before. */
export type CaptionCue = { id: string; startSeconds: number; endSeconds: number; text: string; wordTimes?: boolean }
export type CaptionStyle = 'karaoke' | 'minimal' | 'tiktok' | 'gaming' | 'mrbeast' | 'clean' | 'custom'
export type CaptionStyleOptions = { fontName?: string; textColor?: string; highlightColor?: string; fontSize?: number; position?: 'top' | 'center' | 'bottom' }
export type EditDocument = {
  schemaVersion: 1
  startSeconds: number
  endSeconds: number
  layout: { scale: number; positionX: number; positionY: number; cropX: number; cropY: number; cropWidth: number; cropHeight: number }
  audio: { volume: number; fadeInSeconds: number; fadeOutSeconds: number }
  captions: { enabled: boolean; cues: CaptionCue[]; style: CaptionStyle; styleOptions?: CaptionStyleOptions }
  appearance?: ClipAppearance
}

/**
 * Names, for the activity record, what a save changed: this editor sends the whole document at once, so the parts that
 * differ stand for the commands (docs/index.html#atividade-editor). A save without changes only renders the cut again.
 */
export function savedCommands(before: EditDocument, after: EditDocument): string[] {
  const differs = (a: unknown, b: unknown) => JSON.stringify(a) !== JSON.stringify(b)
  const commands = [
    ...(before.startSeconds !== after.startSeconds || before.endSeconds !== after.endSeconds ? ['clip-cut'] : []),
    ...(differs(before.layout, after.layout) || differs(before.appearance, after.appearance) ? ['clip-layout'] : []),
    ...(differs(before.audio, after.audio) ? ['clip-audio'] : []),
    ...(differs(before.captions, after.captions) ? ['clip-captions'] : []),
  ]
  return commands.length ? commands : ['save-version']
}

/** Whether two times are the same on a screen that takes thousandths. A time read from the transcript has more digits than what is typed. */
export const sameMillisecond = (a: number, b: number) => Math.round(1000 * a) === Math.round(1000 * b)
