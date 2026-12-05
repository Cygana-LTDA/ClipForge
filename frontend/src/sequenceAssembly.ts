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
export type TrackKind = AvKind | 'captions'
export type TrackItem = { id: string; segmentId: string; start: number; end: number; source: SourceRange | null; text: string | null }
type Track = { id: string; kind: TrackKind; unit: 'frame' | 'sample'; items: TrackItem[] }
type Fade = { inFrames: number; outFrames: number }
type Route = { trackId: string; fade: Fade | null }
export type Cue = { id: string; startSeconds: number; endSeconds: number; text: string }
type AssemblyEntry = {
  input: { id: string; captions: Cue[] }; video: Route | null; audio: Route | null; captionsEnabled: boolean
}
export type SequenceDocument = {
  durationFrames: number; frameRate: TimeBase; audioSampleRate: number; segments: Segment[]; tracks: Track[]
  source: { fileName: string; sha256: string; streams: SourceStream[] }
  assembly?: { tracks: { id: string; kind: AvKind; name: string }[]; segments: AssemblyEntry[] }
}
export type SequenceRevision = { revision: RevisionInfo; document: SequenceDocument }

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
  | { op: 'delete-caption'; segmentId: string; cueId: string }
  | { op: 'undo' }

type Changes = { added: string[]; removed: string[]; changed: string[] }
export type AssemblyResult = {
  revision: RevisionInfo | null; document: SequenceDocument
  diff: { beforeFrames: number; afterFrames: number; segments: Changes; tracks: Changes }
}

export const trackLabels: Record<TrackKind, string> = { video: 'Vídeo', audio: 'Áudio', captions: 'Legendas' }
export const trackName = (document: SequenceDocument, id: string, kind: TrackKind) =>
  document.assembly?.tracks.find(track => track.id === id)?.name ?? trackLabels[kind]
