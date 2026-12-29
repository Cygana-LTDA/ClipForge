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
    ...(differs(startingAt(before, after.startSeconds).captions, after.captions) ? ['clip-captions'] : []),
  ]
  return commands.length ? commands : ['save-version']
}

/**
 * The cut starting somewhere else. The times of the captions count from its start, so they go the other way and stay over the same words. Those that end up
 * outside are kept while the person is still choosing, because half of a number that is being typed is another start.
 */
export function startingAt(document: EditDocument, startSeconds: number): EditDocument {
  if (startSeconds === document.startSeconds) return document
  const moved = (seconds: number) => Math.round(1e6 * (seconds + document.startSeconds - startSeconds)) / 1e6
  return { ...document, startSeconds, captions: { ...document.captions,
    cues: document.captions.cues.map(cue => ({ ...cue, startSeconds: moved(cue.startSeconds), endSeconds: moved(cue.endSeconds) })) } }
}

/** The captions that are heard inside the cut, each one ending with it. The server refuses the others. */
export function captionsInside({ startSeconds, endSeconds, captions }: EditDocument): CaptionCue[] {
  return captions.cues.map(cue => ({ ...cue, startSeconds: Math.max(0, cue.startSeconds), endSeconds: Math.min(endSeconds - startSeconds, cue.endSeconds) }))
    .filter(cue => cue.endSeconds > cue.startSeconds)
}

/** Whether two times are the same on a screen that takes thousandths. A time read from the transcript has more digits than what is typed. */
export const sameMillisecond = (a: number, b: number) => Math.round(1000 * a) === Math.round(1000 * b)
