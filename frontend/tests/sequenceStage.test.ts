import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import type { Cue, SequenceDocument, TimedTitle, VideoFinish } from '../src/sequence/base/sequenceAssembly'
import { titlesTrackId } from '../src/sequence/base/sequenceAssembly.ts'
import type { WordHighlight } from '../src/sequence/captions/sequenceWordBox'
import type { MusicBed } from '../src/audio/sequence/sequenceMusic'
import { brokenLines, placedText } from '../src/sequence/stage/stageLetters.ts'
import type { Measure } from '../src/sequence/stage/stageLetters'
import { laid, movement, passage, valueOf } from '../src/sequence/stage/stageMotion.ts'
import { onlyInRender } from '../src/sequence/stage/stageNotices.ts'
import { coversAll, layersAt, shapeOfRecording, throughShader } from '../src/sequence/stage/stagePlan.ts'
import type { Recorded, StageLayer } from '../src/sequence/stage/stagePlan'
import { Comeback, reach } from '../src/sequence/stage/stageReach.ts'
import { heardAt, musicGain } from '../src/sequence/stage/stageSound.ts'
import { textAt, timedPlace } from '../src/sequence/stage/stageText.ts'
import { toneTable } from '../src/sequence/stage/stageTone.ts'
import { litCaption, litWords } from '../src/sequence/stage/stageWords.ts'
import type { FrameFormat } from '../src/shared/frameFormats'

/** What the render answers too: SequenceStageFixtureTests.cs and SequenceStageLayoutTests.cs read the same file. */
const fixture = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/sequence-stage.json', import.meta.url), 'utf8')) as {
  letters: Record<string, number>
  values: { name: string; finish: VideoFinish; parameter: string; clocks: number[]; values: number[] }[]
  corners: { name: string; screen: [number, number]; finish: VideoFinish; clocks: number[]; corners: number[][] }[]
  titles: { title: TimedTitle; frames: number[]; places: [number, number, number][] }[]
  cues: { name: string; from: number; to: number; cue: Cue; words: [number, number, number, number][] }[]
  captions: { name: string; cue: number; size: number; tracking: number; edge: number; highlight: WordHighlight; widest: number; lines: string[]; ends: number[]; lineHeight: number | null; gaps: number[][]
    lit: { word: number; frame: number; scale: number; halfWidth?: number; halfHeight?: number }[] }[]
  music: { name: string; music: MusicBed; trackSeconds: number; speech: [number, number][]; seconds: number[]; gains: number[] }[]
}
const close = (found: number, told: number, what: string, room = 1e-4) => assert.ok(Math.abs(found - told) <= room, `${what}: ${found} ≠ ${told}`)
const measure: Measure = (text, { size, tracking }) => [...text].reduce((sum, letter) => sum + (fixture.letters[letter] ?? .5) * size + tracking, 0)

test('a control has the value that the render gives it, with its curve, its repetition and its tremble', () => {
  for (const { name, finish, parameter, clocks, values } of fixture.values) clocks.forEach((clock, index) => close(valueOf(finish, parameter, clock), values[index], `${name}, ${clock}`))
})

test('a picture that moves has its corners where the render puts them', () => {
  for (const { name, finish, screen: [width, height], clocks, corners } of fixture.corners) clocks.forEach((clock, index) => {
    const [a, b, c, d, e, f] = movement(finish, clock, { width, height })!
    // The canvas of the render has two pixels more on each side.
    const places = [[-2, -2], [width + 2, -2], [-2, height + 2], [width + 2, height + 2]].flatMap(([x, y]) => [a * x + c * y + e + 2, b * x + d * y + f + 2])
    places.forEach((place, corner) => close(place, corners[index][corner], `${name}, ${clock}, ${corner}`, 1e-3))
  })
})

test('a title comes, moves and goes as in the render', () => {
  for (const { title, frames, places } of fixture.titles) frames.forEach((frame, index) => {
    const { x, y, opacity } = timedPlace(title, frame)
    ;[x, y, opacity].forEach((value, part) => close(value, places[index][part], `${title.text}, ${frame}, ${part}`))
  })
})

test('each word is lit in the frames of the render, and the block has the same lines, room and box', () => {
  for (const { name, cue, from, to, words } of fixture.cues) assert.deepEqual(litWords(cue, from, to).map(word => [word.first, word.pieces, word.from, word.to]), words, name)
  for (const { name, cue: index, size, tracking, edge, highlight, widest, lines, ends, lineHeight, gaps, lit } of fixture.captions) {
    const { cue, from, to } = fixture.cues[index]
    const words = litWords(cue, from, to)
    const letters = { family: 'Arial', bold: true, size, tracking }
    const style = { color: '#FFFFFF', outline: edge ? edge - 1 : 0, shadow: edge ? 1 : 0, align: 'left', x: 0, y: 0, plate: false, outlineShown: 1, shadowShown: 1, custom: true }
    const at = (frame: number) => litCaption(cue.text, words, highlight, frame, letters, style, widest, measure)
    const block = at(-1)[0].runs
    const bottoms = [...new Set(block.map(run => run.bottom))]
    const found = bottoms.map(bottom => block.filter(run => run.bottom === bottom))
    assert.deepEqual(found.map(line => line.map(run => run.text).join(' ')), lines, name)
    if (lineHeight !== null) close(bottoms[1] - bottoms[0], lineHeight, `${name}, altura da linha`)
    found.forEach((line, row) => {
      close(line[0].left, ends[row], `${name}, começo da linha ${row}`)
      line.slice(1).forEach((run, place) => close(run.left - line[place].left - measure(`${line[place].text} `, letters), gaps[row][place], `${name}, folga ${row}.${place}`))
    })
    for (const { word, frame, scale, halfWidth, halfHeight } of lit) {
      const [under, over] = at(words[word].from + frame)
      close(over.runs[0].scale, scale, `${name}, palavra ${word}, quadro ${frame}`)
      if (halfWidth !== undefined) { close(over.box!.width / 2, halfWidth, `${name}, caixa ${word}`); close(over.box!.height / 2, halfHeight!, `${name}, caixa ${word}`) }
      // The others never move while one of them is lit.
      for (const run of under.runs) assert.ok(block.some(rest => rest.text === run.text && rest.left === run.left && rest.bottom === run.bottom), name)
    }
  }
})

test('the music has the volume of the render: its entrance, its exit, each turn, and lower under the speech', () => {
  for (const { name, music, trackSeconds, speech, seconds, gains } of fixture.music) seconds.forEach((second, index) =>
    close(musicGain(music, trackSeconds, speech.map(([start, end]) => ({ start, end })), second), gains[index], `${name}, ${second}`))
})

test('a line that does not fit breaks at a space, and the two parts come out alike', () => {
  const letters = { family: 'Arial', bold: true, size: 100, tracking: 0 }
  const even: Measure = text => text.length * 10
  assert.deepEqual(brokenLines('um dois tres quatro', letters, 160, even).map(line => line.text), ['um dois', 'tres quatro'])
  assert.deepEqual(brokenLines('primeira\nsegunda linha', letters, 300, even), [{ text: 'primeira', from: 0 }, { text: 'segunda linha', from: 1 }])
  const [one, two] = placedText('aa\nbbbb', letters, { x: 100, y: 500, align: 'center', hang: 'middle', widest: 900, color: '#fff', lineColors: ['#f00', '#0f0'] }, even)
  assert.deepEqual([one.left, one.bottom, one.color, two.left, two.bottom, two.color], [90, 500, '#f00', 80, 600, '#0f0'])
})

const vertical = { name: 'vertical', width: 1080, height: 1920, textArea: { left: 70 } } as unknown as FrameFormat
const video = (id: string, start: number, end: number, from: number) => ({ id: `${id}:v`, segmentId: id, start, end, source: { streamIndex: 0, startPts: from * 1000, endPts: 0 }, text: null })
const entry = (id: string, startFrame: number, settings: Partial<VideoFinish> = {}, more = {}) => ({ input: { id, captions: [] }, startFrame, video: { trackId: 'v' }, audio: { trackId: 'a' }, captionsEnabled: true,
  videoFinish: { offset: 0, settings: { fit: 'fill', background: 'black', ...settings } }, ...more })
function version(second: Partial<VideoFinish> = {}, more: object = {}, first: object = {}) {
  return { durationFrames: 90, audioSampleRate: 48_000, source: { projectId: 'p', streams: [{ index: 0, timeBase: { numerator: 1, denominator: 1000 } }, { index: 1, timeBase: { numerator: 1, denominator: 48_000 } }] },
    segments: [{ id: 'one', startFrame: 0, endFrame: 30, sourceStartSeconds: 5, sourceEndSeconds: 6 }, { id: 'two', startFrame: 30, endFrame: 60, sourceStartSeconds: 9, sourceEndSeconds: 10 }],
    tracks: [{ id: 'v', kind: 'video', items: [video('one', 0, 30, 5), video('two', 30, 60, 9)] },
      { id: 'a', kind: 'audio', items: [{ id: 'one:a', segmentId: 'one', start: 0, end: 48_000, source: { streamIndex: 1, startPts: 5 * 48_000, endPts: 0 }, text: null }] }],
    assembly: { tracks: [{ id: 'v', kind: 'video', name: 'V' }, { id: 'a', kind: 'audio', name: 'A' }], segments: [entry('one', 0, {}, first), entry('two', 30, second)] }, ...more } as unknown as SequenceDocument
}
const told = (layers: StageLayer[]) => layers.map(layer => layer.kind === 'recorded' ? `${layer.segmentId} ${layer.seconds.toFixed(3)} ${layer.opacity.toFixed(2)} ${Math.round(layer.shift)}` : layer.kind === 'plate' ? layer.color : layer.kind)
test('a live HDR recording is shown with the numbers of its file, as in the render, and an ordinary one takes the short way', () => {
  assert.deepEqual([throughShader(0, true, true), throughShader(0, false, true), throughShader(1, false, true)], [true, false, true])
  // A still of the server already is as the render makes it.
  assert.equal(throughShader(0, true, false), false)
})

const at = (document: SequenceDocument, frame: number) => layersAt(document, frame, new Map(), vertical)

test('a cut goes from the last frame of one piece to the first of the next, and a place without anything is black', () => {
  const plain = version()
  assert.deepEqual([29, 30, 59, 60].map(frame => told(at(plain, frame))), [['one 5.967 1.00 0'], ['two 9.000 1.00 0'], ['two 9.967 1.00 0'], []])
  assert.equal(coversAll(at(plain, 30)[0]), true)
  assert.equal(coversAll({ ...at(plain, 30)[0], opacity: .5 } as Recorded), false)
})

test('a transition keeps the last frame of the piece before under the one that comes in', () => {
  const change = (kind: string) => version({ transition: { kind, frames: 11, curve: 'linear' } as VideoFinish['transition'] })
  assert.deepEqual(told(at(change('dissolve'), 35)), ['one 5.967 1.00 0', 'two 9.167 0.50 0'])
  assert.deepEqual(told(at(change('dip-white'), 32)), ['#fff', 'one 5.967 0.60 0', 'two 9.067 0.00 0'])
  assert.deepEqual(told(at(change('slide-left'), 35)), ['one 5.967 1.00 0', 'two 9.167 1.00 540'])
  assert.deepEqual(told(at(change('dissolve'), 41)), ['two 9.367 1.00 0'])
  assert.equal(passage({ frames: 1, curve: 'linear' }, 0), 0)
})

test('the picture covers the screen from its middle, or shows whole, with its borders cut', () => {
  const lying = { width: 1920, height: 1080 }
  const { width, height } = laid({ fit: 'fill', background: 'black' }, 0, lying, vertical).onScreen
  assert.deepEqual([Math.round(width), height], [3413, 1920])
  const cropped = laid({ fit: 'fit', background: 'black', crop: { left: .25, top: 0, right: .25, bottom: 0 } }, 0, lying, vertical)
  assert.deepEqual([cropped.left, cropped.width, cropped.onScreen.width, cropped.onScreen.height, cropped.cut], [480, 960, 1080, 1215, false])
})

test('the recording is laid by the pixels of the file, and not by the shape in which the browser shows them', () => {
  const vertical = {} as SequenceDocument, lying = { original: { width: 1920, height: 1080, pixelAspect: 4 / 3 } } as SequenceDocument
  const narrow = { width: 1440, height: 1080 }
  assert.deepEqual(shapeOfRecording(vertical, narrow, { width: 1920, height: 1080 }), narrow)
  assert.deepEqual(shapeOfRecording(lying, narrow, { width: 1920, height: 1080 }), { width: 1920, height: 1080 })
  // Filmed standing, and written lying with a note to turn it.
  assert.deepEqual(shapeOfRecording(vertical, { width: 1920, height: 1080 }, { width: 1080, height: 1920 }), { width: 1080, height: 1920 })
  assert.deepEqual(shapeOfRecording(vertical, { width: 0, height: 0 }, { width: 640, height: 360 }), { width: 640, height: 360 })
})

test('the sound of a piece has its volume, its side and its fades, and a silent track has none', () => {
  const settings = (mix: object, keys: object, fade?: object) => {
    const made = version({}, {}, { audio: { trackId: 'a', ...(fade && { fade }) }, audioFinish: { offset: 0, settings: { keys } } })
    made.assembly!.tracks[1].mix = { gain: 0, pan: 0, muted: false, ...mix }
    return made
  }
  const sides = (document: SequenceDocument, frame: number) => heardAt(document, frame, new Map()).map(({ left, right, seconds }) => [left, right, seconds].map(value => +value.toFixed(3)))
  assert.deepEqual(sides(settings({ gain: -6 }, { pan: [{ frame: 0, value: .5, curve: 'linear' }] }), 15), [[.251, .501, 5.5]])
  assert.deepEqual(sides(settings({}, {}, { inFrames: 10, outFrames: 10 }), 5), [[.5, .5, 5.167]])
  assert.deepEqual(sides(settings({ muted: true }, {}), 5), [[0, 0, 5.167]])
  assert.deepEqual(sides(version(), 30), [])
})

test('a title of the version is over the caption, in the middle of its place', () => {
  const style = { font: 'sans', size: 80, bold: true, color: '#FFFFFF', align: 'center', outline: 4, shadow: 1, box: false, tracking: 0, x: 540, y: 300 }
  const made = version({}, {}, { input: { id: 'one', captions: [{ id: 'c', text: 'oi', startSeconds: 0, endSeconds: 1 }] } })
  made.tracks.push({ id: 'c', kind: 'captions', items: [{ id: 'one:caption:c', segmentId: 'one', start: 0, end: 30, source: null, text: 'oi' }] },
    { id: titlesTrackId, kind: 'titles', items: [{ id: 't:title', segmentId: 't', start: 0, end: 60, source: null, text: 'oi' }] } as never)
  made.assembly!.titles = [{ id: 't', text: 'oi', startFrame: 0, endFrame: 60, style }]
  const [caption, title] = textAt(made, 10, new Map(), { format: vertical, presets: {} }, measure)
  // The caption stands on its place, and the title has it in the middle. Without a style of its own the caption is the one of the cut.
  assert.deepEqual([caption.letters.size, caption.runs[0].bottom, caption.outline], [68, 1500, 5])
  assert.deepEqual([title.letters.size, title.runs[0].bottom, title.outline], [80, 340, 4])
})

test('what only the render does is said by name, and nothing is said when the version uses none of it', () => {
  assert.deepEqual(onlyInRender(version()), [])
  const names = (document: SequenceDocument) => onlyInRender(document).map(notice => notice.id)
  const voice = version({}, {}, { audioFinish: { offset: 0, settings: { voice: { lowCut: 50 } } } })
  assert.deepEqual(names(voice), ['voice'])
  // The segment goes without the treatment that its track has.
  const off = version({}, {}, { audioFinish: { offset: 0, settings: { voice: {} } } })
  off.assembly!.segments[1].audio = null
  off.assembly!.tracks[1].mix = { gain: 0, pan: 0, muted: false, voice: { lowCut: 50 } }
  assert.deepEqual(names(off), [])
  assert.deepEqual(names(version({ grade: { version: 1, mathVersion: 2, layers: [], grain: { enabled: true, values: {} } } as never })), ['grain'])
})

test('brightness, contrast and saturation have the strength of the filter that the render uses', () => {
  const key = (value: number) => [{ frame: 0, value, curve: 'linear' }]
  const picture = Uint8Array.from([90, 120, 150, 150, 110, 90, 100, 100, 100, 160, 160, 160, 110, 150, 100, 140, 100, 150])
  const settings = [[.1, 1, 1], [0, 1.3, 1], [0, 1, .5], [-.08, 1.2, 1.4]]
  // As SequenceFinishFilters.cs writes it, over the numbers of a video: one frame for each.
  const eq = settings.map(([brightness, contrast, saturation], index) => `eq=brightness='${brightness}':contrast='${contrast}':saturation='${saturation}':eval=frame:enable='eq(n,${index})'`)
  const frames = execFileSync('ffmpeg', ['-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '6x1', '-i', '-', '-vf',
    ['scale=out_color_matrix=bt709:out_range=tv', 'format=yuv444p', ...eq, 'scale=in_color_matrix=bt709:in_range=tv', 'format=rgb24'].join(','),
    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], { input: Buffer.concat(settings.map(() => picture)) })
  assert.equal(frames.length, settings.length * picture.length)
  for (const [turn, [brightness, contrast, saturation]] of settings.entries()) {
    const told = frames.subarray(turn * picture.length, (turn + 1) * picture.length)
    const { values } = toneTable({ keys: { brightness: key(brightness), contrast: key(contrast), saturation: key(saturation) } } as unknown as VideoFinish, 0)!
    const at = (corner: number, channel: number) => values[3 * corner + channel]
    told.forEach((value, index) => {
      const [channel, first] = [index % 3, index - index % 3]
      const found = 255 * [0, 1, 2].reduce((sum, axis) => sum + picture[first + axis] / 255 * (at(1 << axis, channel) - at(0, channel)), at(0, channel))
      // The filter cuts light and colour down to whole numbers, which takes up to 6 levels off a strong mixture of the three. Twice the brightness would be 30.
      close(found, value, `${[brightness, contrast, saturation]}, ${index}`, 6)
    })
  }
})

test('a server that does not answer is not a file that is not there, and its return is told once', async () => {
  const real = globalThis.fetch
  try {
    const answers: Record<string, () => Response> = { there: () => new Response('x', { status: 206 }), gone: () => new Response(null, { status: 404 }), away: () => new Response(null, { status: 502 }) }
    globalThis.fetch = async url => { if (!answers[String(url)]) throw new TypeError('Failed to fetch'); return answers[String(url)]() }
    assert.deepEqual(await Promise.all(['there', 'gone', 'away', 'nobody'].map(reach)), ['there', 'gone', 'away', 'away'])
  } finally { globalThis.fetch = real }
  let asked = 0, told = 0
  await new Promise<void>(resolve => {
    const comeback = new Comeback(async () => ++asked === 3, () => { told++; resolve() }, 1)
    comeback.lose()
    comeback.lose()
  })
  assert.deepEqual([asked, told], [3, 1])
  const stopped = new Comeback(async () => { asked++; return true }, () => { told++ }, 1)
  stopped.lose()
  stopped.stop()
  await new Promise(resolve => setTimeout(resolve, 20))
  assert.deepEqual([asked, told], [3, 1])
})
