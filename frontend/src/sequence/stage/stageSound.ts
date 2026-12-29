/**
 * How loud each thing is at one frame: the arithmetic of SequenceRenderSound.cs and of MusicGain.cs, which the fixture sequence-stage.json holds
 * to the same numbers. The treatment of the voice is not here: only the render does it.
 */
import type { AssemblyEntry, SequenceDocument, TrackMix } from '../base/sequenceAssembly'
import { sampleKeys } from '../base/sequenceEasing.ts'
import type { MusicBed } from '../../audio/sequence/sequenceMusic'
import { editOf, secondsAt, soundFade } from './stagePlan.ts'
import type { CutEdits } from './stagePlan'
import { faded } from './stageMotion.ts'

/** The two sides of the sound, each one a factor. */
export type Sides = { left: number; right: number }
export type Heard = Sides & { segmentId: string; itemId: string; seconds: number }
const factor = (decibels: number) => 10 ** (decibels / 20)

/** What the volume, the entrance, the exit and the table of the track leave of a segment. `frame` is of the segment, and may be between two. */
export function sidesOf(entry: AssemblyEntry | undefined, mix: TrackMix | undefined, volume: number, fade: { inFrames: number; outFrames: number }, frame: number, length: number): Sides {
  if (mix?.muted) return { left: 0, right: 0 }
  const { keys } = entry?.audioFinish?.settings ?? {}
  const now = (name: string) => keys?.[name]?.length ? sampleKeys(keys[name], (entry?.audioFinish?.offset ?? 0) + frame) : 0
  const [gain, pan] = [volume * faded(fade, frame, length) * factor(now('gain') + (mix?.gain ?? 0)), now('pan')]
  return { left: gain * Math.min(1, 1 - pan) * Math.min(1, 1 - (mix?.pan ?? 0)), right: gain * Math.min(1, 1 + pan) * Math.min(1, 1 + (mix?.pan ?? 0)) }
}

/** The pieces of the recording that are heard at a frame, each with its two sides. */
export function heardAt(document: SequenceDocument, at: number, edits: CutEdits): Heard[] {
  const samples = document.audioSampleRate / 30
  return document.tracks.filter(track => track.kind === 'audio').flatMap(track => track.items.flatMap((item): Heard[] => {
    if (!item.source || item.start > at * samples || item.end <= at * samples) return []
    const segment = document.segments.find(candidate => candidate.id === item.segmentId)
    if (!segment) return []
    const entry = document.assembly?.segments.find(candidate => candidate.input.id === segment.id)
    const edit = editOf(segment, edits)
    const mix = document.assembly?.tracks.find(candidate => candidate.id === track.id)?.mix
    return [{ segmentId: segment.id, itemId: item.id, seconds: secondsAt(document, { ...item, start: item.start / samples }, at),
      ...sidesOf(entry, mix, edit?.audio.volume ?? 1, soundFade(document, entry, edit), at - segment.startFrame, segment.endFrame - segment.startFrame) }]
  }))
}

export type Speech = { start: number; end: number }
const attack = .12, release = .35, ducked = .25, sameBreath = .25
/** Where the sound of a repeated song is joined to its own start, it goes down and up in 5 ms. */
const seam = 240 / 48_000

/** Where there is speech under the music, in seconds of the sequence: the words of each segment that is heard, joined when they are of the same breath. */
export function speechUnder(document: SequenceDocument, wordsOf: (transcriptId: string) => { startSeconds: number; endSeconds: number }[]): Speech[] {
  const music = document.assembly?.music
  if (!music?.duckDb) return []
  const muted = new Set(document.assembly!.tracks.filter(track => track.mix?.muted).map(track => track.id))
  const frames = (seconds: number, round: (value: number) => number) => { const value = seconds * 30; const whole = Math.round(value); return Math.abs(value - whole) < 1e-6 ? whole : round(value) }
  const spoken = document.segments.flatMap(segment => {
    const entry = document.assembly!.segments.find(candidate => candidate.input.id === segment.id)
    if (!entry?.audio || muted.has(entry.audio.trackId) || !segment.transcript || segment.startFrame >= music.endFrame || segment.endFrame <= music.startFrame) return []
    const [from, to] = [segment.sourceStartSeconds, segment.sourceEndSeconds]
    return wordsOf(segment.transcript.revisionId).filter(word => word.endSeconds > from && word.startSeconds < to && word.endSeconds > word.startSeconds).map(word => ({
      start: (segment.startFrame + frames(Math.max(word.startSeconds, from) - from, Math.floor)) / 30, end: (segment.startFrame + frames(Math.min(word.endSeconds, to) - from, Math.ceil)) / 30 }))
  }).sort((a, b) => a.start - b.start)
  const joined: Speech[] = []
  for (const word of spoken) {
    const last = joined[joined.length - 1]
    if (last && word.start - last.end < sameBreath) last.end = Math.max(last.end, word.end)
    else joined.push(word)
  }
  return joined
}

/** The volume of the music at a moment of the sequence, in seconds. `trackSeconds`: the whole length of its file. */
export function musicGain(music: MusicBed, trackSeconds: number, speech: Speech[], seconds: number): number {
  const [place, length] = [seconds - music.startFrame / 30, (music.endFrame - music.startFrame) / 30]
  if (place < 0 || place >= length) return 0
  const ramp = (at: number, over: number) => over <= 0 || at >= over ? 1 : at / over
  let gain = factor(music.gainDb) * ramp(place, music.fadeInFrames / 30) * ramp(length - place, music.fadeOutFrames / 30)
  const period = music.loop ? trackSeconds - music.fromSeconds : Infinity
  if (length > period) {
    const turn = Math.floor(place / period)
    if (turn > 0) gain *= ramp(place - turn * period, seam)
    if ((turn + 1) * period < length) gain *= ramp((turn + 1) * period - place, seam)
  }
  if (!music.duckDb || !speech.length) return gain
  const under = speech.reduce((least, { start, end }) => Math.min(least, seconds >= start && seconds <= end ? ducked
    : seconds < start && seconds > start - attack ? 1 - (1 - ducked) * (seconds - start + attack) / attack
      : seconds > end && seconds < end + release ? ducked + (1 - ducked) * (seconds - end) / release : 1), 1)
  return gain * (1 - (1 - factor(-music.duckDb)) * (1 - under) / (1 - ducked))
}

/** The place inside the file of the music at a moment of the sequence. */
export function musicPlace(music: MusicBed, trackSeconds: number, seconds: number): number {
  const place = seconds - music.startFrame / 30
  const period = trackSeconds - music.fromSeconds
  return music.fromSeconds + (music.loop && period > 0 ? place % period : place)
}
