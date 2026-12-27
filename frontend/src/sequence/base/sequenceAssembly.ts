import type { FrameFormatName } from '../../shared/frameFormats'
import type { WordHighlight } from '../captions/sequenceWordBox'
import type { FramingCapabilities } from '../framing/SequenceFramingFields'
import type { ColorCapabilities, Grade } from '../../color/sequenceColor'
import type { FadeOperation } from '../finish/sequenceFade'
import type { SourceFraming } from '../framing/sequenceFraming'
import type { PictureFit } from './sequenceFormat'
import type { MusicBed, MusicOperation } from '../sound/sequenceMusic'
import type { AudioFinish, VoiceCapabilities, VoiceFinish } from '../sound/sequenceVoice'

export type TranscriptPin = { revisionId: string; contentHash: string }
export type WordRange = { transcriptRevisionId: string; contentHash: string; startWordIndex: number; endWordIndex: number }
export type RevisionInfo = {
  id: string; parentRevisionId: string | null; number: number; name: string; restoredFromRevisionId: string | null
}
export type SegmentInput = { id: string; editRevisionId: string | null }
export type Segment = SegmentInput & {
  clipId: string | null; label: string; sourceStartSeconds: number; sourceEndSeconds: number
  startFrame: number; endFrame: number; transcript: TranscriptPin | null
}
type TimeBase = { numerator: number; denominator: number }
type SourceStream = { index: number; kind: AvKind; timeBase: TimeBase; sampleRate: number | null }
type SourceRange = { streamIndex: number; startPts: number; endPts: number }
export type AvKind = 'video' | 'audio'
export type TrackKind = AvKind | 'captions' | 'titles' | 'graphics' | 'music'
export type TrackItem = { id: string; segmentId: string; start: number; end: number; source: SourceRange | null; text: string | null; assetId?: string }
type Track = { id: string; kind: TrackKind; unit: 'frame' | 'sample'; items: TrackItem[] }
type Fade = { inFrames: number; outFrames: number }
type Route = { trackId: string; fade: Fade | null }
export type CaptionPosition = { x: number; y: number }
/** A transcribed word inside a caption: `text` is what was heard, `shown` how many pieces of the displayed text it owns (1 when absent). */
export type CueWord = { index: number; startSeconds: number; endSeconds: number; text: string; shown?: number }
export type Cue = { id: string; startSeconds: number; endSeconds: number; text: string; position?: CaptionPosition; words?: CueWord[] }
export type CaptionLayout = { op: 'layout-caption'; segmentId: string; cueId: string; text?: string; position?: CaptionPosition; clearPosition?: boolean }
export type CaptionPreview = { operationIndex: number; startFrame: number; endFrame: number }
export type FinishKey = { frame: number; value: number; curve: string }
export type FinishKeys = Record<string, FinishKey[]>
type TimedFinish<T> = { settings: T; offset: number }
export type VideoFinish = {
  fit?: string; background?: string; blur?: number
  crop?: { left: number; top: number; right: number; bottom: number }
  transition?: { kind: string; frames: number; curve: string }
  keys?: FinishKeys; framing?: SourceFraming
  /** Repetition and tremble, written by an agent. The form shows them and sends them back untouched. */
  live?: Record<string, { repeat?: object; wobble?: object; frames?: number }>
  /** The colour, which has its own panel (docs/index.html#cor-tela). */
  grade?: Grade
}
export type FinishType = {
  font: string; size: number; bold: boolean; color: string; align: string; outline: number
  shadow: number; box: boolean; tracking: number; x: number; y: number; weight?: 'heavy'
}
export type TrackMix = { gain: number; pan: number; muted: boolean; voice?: VoiceFinish }
export type TextFinish = { title?: string; titleStyle?: FinishType; captionStyle?: FinishType; keys?: FinishKeys
  highlight?: WordHighlight }
/** Title that owns frames [startFrame, endFrame) of the sequence and crosses cuts. */
export type TimedTitle = {
  id: string; text: string; startFrame: number; endFrame: number; style: FinishType
  lineColors?: string[]; fadeInFrames?: number; fadeOutFrames?: number
  /** Movement of x, y and opacity, in frames from the start of the title. */
  keys?: FinishKeys
}
export type FinishParameter = { default: number; min: number; max: number; unit: string }
export type FinishCapabilities = {
  video: Record<string, FinishParameter>; audio: Record<string, FinishParameter>; title: Record<string, FinishParameter>
  timedTitle: Record<string, FinishParameter>; motion: { curves: string[]; maxFrames: number }
  curves: string[]; transitions: string[]; fonts: string[]; heavyFonts: string[]; maxKeys: number; maxTransition: number; maxAnimatedTitle: number
  maxTimedTitles: number; maxTitleFade: number; wordCaptions: { maxWordsPerBlock: number; maxHighlightScale: number
    box: { maxRadius: number; maxPadding: number; maxBorder: number; maxMoveFrames: number; maxOvershoot: number; minEnterScale: number } }
  videoPresets: Record<string, VideoFinish>; textPresets: Record<string, FinishType>; mixPresets: Record<string, TrackMix>
  framing: FramingCapabilities; voice: VoiceCapabilities
  /** Absent in an API from before the colour panel. */
  grade?: ColorCapabilities; gradeMotion?: { maxFrames: number }
  gradeUse?: { lut: { maxBytes: number }; cubeSizes: number[]; style: { maxName: number } }
}
export type AssemblyEntry = {
  input: { id: string; captions: Cue[] }; video: Route | null; audio: Route | null; captionsEnabled: boolean
  videoFinish?: TimedFinish<VideoFinish>; audioFinish?: TimedFinish<AudioFinish>
  textFinish?: TimedFinish<TextFinish>; fastFade?: boolean
}
export const brollTrackId = 'broll:video'
export type BrollAsset = {
  id: string
  media: { sha256: string; extension: 'jpg' | 'png' | 'webp' | 'mp4'; bytes: number; durationSeconds: number | null }
  credit: { title: string; creator: string; license: string; authorization: string; accessedAt: string; restrictions: string | null
    sourceUrl: string | null; licenseUrl: string | null; reviewFlags: string[]
  }
}
export type BrollPlacement = { id: string; startFrame: number; endFrame: number; asset: BrollAsset; picture?: PictureFit }
export type BrollOperation = { op: 'put-broll'; id: string; assetId: string; startFrame: number; endFrame: number; creditsConfirmed: true; picture?: PictureFit }
  | { op: 'delete-broll'; id: string }
/** Graphics track of clipforge.sequence-document v5: animation overlays (RGBA MOV) composed above video and B-roll. */
export const graphicsTrackId = 'graphics:overlay'
export type GraphicsItem = {
  id: string; animationProjectId: string; animationRevisionId: string; documentSha256: string
  /** Animation frames [fromFrame, toFrame) shown 1:1 at sequence frames [startFrame, endFrame). */
  fromFrame: number; toFrame: number; startFrame: number; endFrame: number
  overlay: { renderJobId: string; sha256: string; bytes: number }
  opacity?: number
}
export type GraphicsOperation = {
  op: 'put-graphics'; id: string; animationProjectId: string; animationRevisionId: string
  fromFrame: number; toFrame: number; startFrame: number; opacity?: number
} | { op: 'delete-graphics'; id: string }
export type SequenceDocument = {
  /** Absent, the vertical (docs/index.html#formato-sequencia). */
  format?: FrameFormatName
  /** Only in the horizontal: how the recording is seen, and the choice made for one of another shape. */
  original?: { width: number; height: number; fit?: string; background?: string }
  durationFrames: number; frameRate: TimeBase; audioSampleRate: number; segments: Segment[]; tracks: Track[]
  source: { projectId: string; fileName: string; sha256: string; streams: SourceStream[] }
  assembly?: { tracks: { id: string; kind: AvKind; name: string; mix?: TrackMix }[]; segments: AssemblyEntry[]; titles?: TimedTitle[]; music?: MusicBed; fastFade?: boolean
    /** The colour of the whole sequence, after the one of each segment. */
    grade?: Grade }
  broll?: { baseVersion: number; items: BrollPlacement[] }
  graphics?: { baseVersion: number; items: GraphicsItem[] }
}
export type SequenceRevision = { revision: RevisionInfo; document: SequenceDocument }
export type ZoomPreset = 'in' | 'out' | 'punch-in' | 'progressive'
export const zoomNames: Record<ZoomPreset, string> = {
  in: 'Aproximar', out: 'Afastar', 'punch-in': 'Punch-in', progressive: 'Zoom progressivo',
}
export type ZoomCapabilities = { presets: Record<ZoomPreset, { factor: number; rampFrames: number; requiresReturn: boolean }> }
type ZoomWord = { transcriptRevisionId: string; contentHash: string; index: number }
export type ZoomOperation = {
  op: 'zoom'; segmentId: string; preset: ZoomPreset; region: { x: number; y: number; width: number; height: number }
  factor: number; rampFrames: number; returnFrame?: number; curve?: string
} & ({ atFrame: number } | { word: ZoomWord })
export type ZoomPreview = { operationIndex: number; frames: { before: number | null; during: number; after: number | null } }

/** Captions built from the words of a transcript revision; without the two indexes, the whole segment. */
export type WordCaptions = {
  op: 'word-captions'; segmentId: string; transcriptRevisionId: string; contentHash: string; maxWords: number
  startWordIndex?: number; endWordIndex?: number; position?: CaptionPosition
}

type Gap = 'keep' | 'close'
export type Operation =
  | { op: 'split'; segmentId: string; newSegmentId: string; atFrame: number }
  | ({ op: 'trim'; segmentId: string; gap: Gap } & ({ fromFrame: number; toFrame: number } | { words: WordRange }))
  | { op: 'move'; segmentId: string; atFrame: number }
  | { op: 'insert'; newSegmentId: string; editRevisionId: string | null; atFrame: number; placement: 'gap' | 'ripple'; words?: WordRange }
  | { op: 'delete'; segmentId: string; gap: Gap }
  | { op: 'add-track'; trackId: string; kind: AvKind; name: string }
  | { op: 'route'; segmentId: string; kind: AvKind; trackId: string | null }
  | { op: 'fade'; segmentId: string; kind: AvKind; inFrames: number; outFrames: number }
  | { op: 'captions'; segmentId: string; enabled: boolean }
  | { op: 'put-caption'; segmentId: string; cueId: string; text: string; fromFrame?: number; toFrame?: number }
  | CaptionLayout
  | { op: 'delete-caption'; segmentId: string; cueId: string }
  | WordCaptions
  | { op: 'finish-video'; segmentId: string; settings: VideoFinish | null; preserveClock?: boolean }
  | ZoomOperation
  | { op: 'finish-audio'; segmentId: string; settings: AudioFinish | null; preserveClock?: boolean }
  | { op: 'finish-text'; segmentId: string; settings: TextFinish | null }
  | { op: 'mix-track'; trackId: string; settings: TrackMix | null }
  | BrollOperation
  | GraphicsOperation
  | ({ op: 'put-title' } & TimedTitle)
  | { op: 'delete-title'; id: string }
  | MusicOperation
  | FadeOperation
  | { op: 'grade-sequence'; settings: Grade | null }
  | { op: 'undo' }

type Changes = { added: string[]; removed: string[]; changed: string[] }
export type AssemblyResult = {
  revision: RevisionInfo | null; document: SequenceDocument
  diff: { beforeFrames: number; afterFrames: number; segments: Changes; tracks: Changes }
  zoomPreviews?: ZoomPreview[]
  captionPreviews?: CaptionPreview[]
  /** What the text asks for and will not get, such as a font this machine does not have. Never blocks the batch. */
  warnings?: { code: string; message: string }[]
}

export const trackLabels: Record<TrackKind, string> = {
  video: 'Vídeo', audio: 'Áudio', captions: 'Legendas', titles: 'Títulos', graphics: 'Gráficos', music: 'Música',
}
export const trackName = (document: SequenceDocument, id: string, kind: TrackKind) =>
  id === brollTrackId ? 'B-roll' : id === graphicsTrackId ? 'Gráficos' : document.assembly?.tracks.find(track => track.id === id)?.name ?? trackLabels[kind]

export function readCaptionLayout(data: FormData, segmentId: string, cueId: string): CaptionLayout {
  const placement = data.get('layoutPlacement')
  return {
    op: 'layout-caption', segmentId, cueId, text: String(data.get('layoutText') ?? ''),
    ...(placement === 'set' && { position: { x: Number(data.get('layoutX')), y: Number(data.get('layoutY')) } }),
    ...(placement === 'clear' && { clearPosition: true }),
  }
}

export function readWordCaptions(data: FormData, segmentId: string, range: boolean): WordCaptions {
  const transcriptRevisionId = String(data.get('transcriptRevisionId') ?? '')
  if (!transcriptRevisionId) throw new Error('Escolha uma revisão de transcrição disponível.')
  return {
    op: 'word-captions', segmentId, transcriptRevisionId, contentHash: String(data.get('contentHash') ?? ''),
    maxWords: Number(data.get('maxWords')),
    ...(range && { startWordIndex: Number(data.get('startWordIndex')), endWordIndex: Number(data.get('endWordIndex')) }),
    ...(data.has('wordPlacement') && { position: { x: Number(data.get('wordX')), y: Number(data.get('wordY')) } }),
  }
}
