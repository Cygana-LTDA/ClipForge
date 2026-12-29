import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { projectOperations } from '../src/sequence/base/projectOperations.ts'
import type { Operation, SequenceDocument, TrackItem } from '../src/sequence/base/sequenceAssembly.ts'
import { move, remove, split, step, subjectOf, trim, trimAtLine } from '../src/sequence/timeline/gestures.ts'
import type { Answer, Subject } from '../src/sequence/timeline/gestures.ts'
import { hold, marksBeyond, marksOf } from '../src/sequence/timeline/magnet.ts'

// The version of the examples: the pieces 1 [0, 120), 2 [120, 180) and 3 [180, 330) in a row, and 4 [400, 430) on another layer.
const { document } = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/gestures.json', import.meta.url), 'utf8')) as { document: SequenceDocument }
const bare: SequenceDocument = { ...document, broll: undefined, graphics: undefined, assembly: { ...document.assembly!, titles: undefined, music: undefined } }
const ids = document.segments.map(segment => segment.id)
const item = (of: SequenceDocument, trackId: string, index = 0) => {
  const track = of.tracks.find(track => track.id === trackId)!
  return subjectOf(of, track, track.items[index] as TrackItem)
}
const piece = (index: number, of = document) => item(of, 'video', index)
const why = (answer: Answer) => 'why' in answer ? answer.why : ''
const steps = (answer: Answer) => { assert.ok('steps' in answer, why(answer)); return answer.steps }
const spans = (of: SequenceDocument, operations: Operation[]) => projectOperations(of, operations).segments.map(({ id, startFrame, endFrame }) => `${ids.indexOf(id) + 1}: ${startFrame}-${endFrame}`)

test('dividing cuts the piece under the line, and the one that is chosen when both are there', () => {
  assert.deepEqual(split(document, 130, null, 'new'), { name: 'Dividir · trecho 2', steps: [{ op: 'split', segmentId: ids[1], newSegmentId: 'new', atFrame: 130 }] })
  const layers = { ...bare, segments: [...bare.segments, { ...bare.segments[0], id: 'over', startFrame: 0, endFrame: 200 }] }
  assert.match(JSON.stringify(split(layers, 130, { kind: 'segment', id: 'over', start: 0, end: 200, called: '' }, 'new')), /"segmentId":"over"/)
  assert.match(why(split(document, null, null, 'new')), /régua/)
  assert.match(why(split(document, 350, null, 'new')), /nenhum trecho/)
  assert.match(why(split(document, 120, null, 'new')), /bem no começo/)
  assert.match(why(split({ ...document, segments: Array(50).fill(document.segments[0]) }, 60, null, 'new')), /50 trechos, o máximo/)
})

test('trimming at the line keeps what the line does not cut, and equals dividing there and deleting', () => {
  const start = trimAtLine(bare, 'start', 130, null), end = trimAtLine(bare, 'end', 130, null)
  assert.deepEqual([start, end], [
    { name: 'Aparar o começo · trecho 2', at: 120, steps: [{ op: 'trim', segmentId: ids[1], fromFrame: 10, toFrame: 60, gap: 'close' }] },
    { name: 'Aparar o fim · trecho 2', at: 130, steps: [{ op: 'trim', segmentId: ids[1], fromFrame: 0, toFrame: 10, gap: 'close' }] }])
  assert.deepEqual(spans(bare, steps(end)), spans(bare, [{ op: 'split', segmentId: ids[1], newSegmentId: 'new', atFrame: 130 }, { op: 'delete', segmentId: 'new', gap: 'close' }]))
  assert.deepEqual(spans(bare, steps(trimAtLine(bare, 'start', 130, null, true))), ['1: 0-120', '2: 130-180', '3: 180-330', '4: 400-430'])
  assert.match(why(trimAtLine(bare, 'start', 120, null)), /já está no começo/)
  assert.match(why(trimAtLine(bare, 'end', 120, null)), /não sobraria nada/)
  // The line decides among the pieces, also when another one is chosen.
  assert.equal((trimAtLine(bare, 'start', 10, piece(1, bare)) as { name: string }).name, 'Aparar o começo · trecho 1')
  assert.match(why(trimAtLine(document, 'start', 440, item(document, 'broll:video'))), /fora do que você escolheu/)
})

test('an edge that goes out brings the recording back, and what comes after moves away', () => {
  const start = trim(bare, piece(1, bare), 'start', 90), end = trim(bare, piece(1, bare), 'end', 210)
  assert.deepEqual([start, end], [
    { name: 'Esticar o começo · trecho 2', at: 120, steps: [{ op: 'extend', segmentId: ids[1], startFrames: 30, endFrames: 0, placement: 'ripple' }] },
    { name: 'Esticar o fim · trecho 2', at: 209, steps: [{ op: 'extend', segmentId: ids[1], startFrames: 0, endFrames: 30, placement: 'ripple' }] }])
  for (const answer of [start, end]) assert.deepEqual(spans(bare, steps(answer)), ['1: 0-120', '2: 120-210', '3: 210-360', '4: 430-460'])
  // Trimmed back, it is the version that there was. Only `rest` says that it was longer once.
  const longer = projectOperations(bare, steps(end))
  const seen = (of: SequenceDocument) => JSON.parse(JSON.stringify(of, (key, value: unknown) => key === 'rest' ? undefined : value)) as unknown
  assert.deepEqual(seen(projectOperations(longer, steps(trim(longer, piece(1, longer), 'end', 180)))), seen(projectOperations(bare, [])))
})

test('an edge that reaches what a split forgot says so, and only then', () => {
  const { sourceStartSeconds, sourceEndSeconds } = bare.segments[1]
  const cut = { ...bare, assembly: { ...bare.assembly!, segments: bare.assembly!.segments.map((entry, index) => index === 1
    ? { ...entry, rest: { startSeconds: 0, endSeconds: 60, forgot: [
      { startSeconds: 0, endSeconds: sourceStartSeconds - 1 }, { startSeconds: sourceEndSeconds + 1, endSeconds: sourceEndSeconds + 2 }] } } : entry) } }
  const warns = (edge: 'start' | 'end', to: number) => (trim(cut, piece(1, cut), edge, to) as { warns?: string }).warns
  assert.deepEqual([warns('start', 90), warns('end', 210)], [undefined, undefined])
  for (const said of [warns('start', 89), warns('end', 211)]) assert.match(said!, /antes de dividir, não voltou/)
})

test('with Shift an edge takes only the free space, and stops at the neighbour', () => {
  const last = item(bare, 'video-2')
  assert.deepEqual(trim(bare, last, 'start', 385, true), { name: 'Esticar o começo · trecho 4', at: 385, steps: [{ op: 'extend', segmentId: ids[3], startFrames: 15, endFrames: 0, placement: 'gap' }] })
  const spaced = projectOperations(bare, [{ op: 'move', segmentId: ids[2], atFrame: 200 }])
  assert.deepEqual(steps(trim(spaced, piece(1, spaced), 'end', 300, true)), [{ op: 'extend', segmentId: ids[1], startFrames: 0, endFrames: 20, placement: 'gap' }])
  assert.match(why(trim(bare, piece(1, bare), 'end', 300, true)), /espaço livre.*Solte o Shift/)
})

test('an edge stops where the recording begins and ends, and never leaves the piece empty', () => {
  assert.match(why(trim(bare, piece(0, bare), 'start', -20)), /gravação original começa aqui/)
  assert.deepEqual(steps(trim(bare, piece(1, bare), 'start', -900)), [{ op: 'extend', segmentId: ids[1], startFrames: 300, endFrames: 0, placement: 'ripple' }])
  assert.deepEqual(steps(trim(bare, piece(1, bare), 'end', 9000)), [{ op: 'extend', segmentId: ids[1], startFrames: 0, endFrames: 1440, placement: 'ripple' }])
  const all = projectOperations(bare, steps(trim(bare, piece(1, bare), 'end', 9000)))
  assert.match(why(trim(all, piece(1, all), 'end', 9000)), /gravação original termina aqui/)
  const over = { ...bare, segments: bare.segments.map((segment, index) => index === 3 ? { ...segment, startFrame: 130, endFrame: 160 } : segment) }
  assert.match(why(trim(over, piece(1, over), 'end', 200)), /outra camada.*Shift/i)
  assert.deepEqual(steps(trim(bare, piece(1, bare), 'start', 999)), [{ op: 'trim', segmentId: ids[1], fromFrame: 59, toFrame: 60, gap: 'close' }])
})

test('deleting closes the space, unless the person asks for it empty', () => {
  assert.deepEqual(remove(bare, piece(1, bare)), { name: 'Apagar · trecho 2', at: 120, steps: [{ op: 'delete', segmentId: ids[1], gap: 'close' }] })
  assert.deepEqual(spans(bare, steps(remove(bare, piece(1, bare), true))), ['1: 0-120', '3: 180-330', '4: 400-430'])
  assert.match(why(remove(document, null)), /Escolha antes/)
  const over = { ...bare, segments: bare.segments.map((segment, index) => index === 3 ? { ...segment, startFrame: 130, endFrame: 160 } : segment) }
  assert.match(why(remove(over, piece(1, over))), /outra camada.*Shift/i)
  assert.ok('steps' in remove(over, piece(1, over), true))
})

test('what has a time of its own cannot be left after the end of the video', () => {
  const late = { ...bare, assembly: { ...bare.assembly!, titles: [{ ...document.assembly!.titles![0], startFrame: 400, endFrame: 450, text: 'Fim' }] } }
  assert.match(why(remove(late, piece(0, late))), /O título «Fim» termina em 0:15,0, depois do fim novo do vídeo/)
  assert.ok('steps' in remove(late, piece(0, late), true))
})

test('the music gets shorter with the video, and keeps everything else', () => {
  const music = { assetId: 'm', startFrame: 30, endFrame: 440, fromSeconds: 2, gainDb: -18, fadeInFrames: 15, fadeOutFrames: 45, duckDb: 9, loop: true }
  const under = (more: Partial<typeof music>): SequenceDocument => ({ ...bare, assembly: { ...bare.assembly!, music: { ...music, ...more } } })
  const cut = { op: 'delete', segmentId: ids[1], gap: 'close' }
  assert.deepEqual(remove(under({}), piece(1)), { name: 'Apagar · trecho 2', at: 120, steps: [cut, { op: 'put-music', ...music, endFrame: 390 }] })
  assert.deepEqual(steps(trim(under({}), piece(2), 'end', 240)).at(-1), { op: 'put-music', ...music, endFrame: 360 })
  // The one that goes to the end only needs it when its entrance and exit do not fit any more.
  assert.deepEqual(steps(remove(under({ endFrame: 450 }), piece(1))), [cut])
  assert.deepEqual(steps(remove(under({ startFrame: 370, endFrame: 450 }), piece(1))), [cut, { op: 'put-music', ...music, startFrame: 370, endFrame: 390, fadeOutFrames: 5 }])
  assert.deepEqual(steps(remove(under({ endFrame: 390 }), piece(1))), [cut])
  // With the space kept the video is as long as it was.
  assert.equal(steps(remove(under({}), piece(1), true)).length, 1)
  assert.deepEqual(remove(under({ startFrame: 400 }), piece(1)), { name: 'Apagar · trecho 2 · a música saiu junto', at: 120, steps: [cut, { op: 'delete-music' }] })
})

test('a piece dropped over another changes the order, and everything settles', () => {
  const later = move(bare, piece(0, bare), 40), earlier = move(bare, piece(2, bare), 10)
  assert.deepEqual(spans(bare, steps(later)), ['2: 0-60', '1: 60-180', '3: 180-330', '4: 400-430'])
  assert.deepEqual([(later as { beside?: string }).beside, 'at' in later && later.at], ['antes do trecho 3', 60])
  assert.deepEqual(spans(bare, steps(earlier)), ['3: 0-150', '1: 150-270', '2: 270-330', '4: 400-430'])
  // How each one appears and goes away is what it was.
  const fades = (of: SequenceDocument) => Object.fromEntries(of.assembly!.segments.map(entry => [entry.input.id, [entry.video?.fade, entry.audio?.fade]]))
  assert.deepEqual(fades(projectOperations(bare, steps(later))), fades(bare))
  assert.deepEqual(spans(bare, steps(move(bare, piece(0, bare), 209))), ['2: 0-60', '3: 60-210', '1: 210-330', '4: 400-430'])
})

test('in a free place it stays there, and near a neighbour it leans on it', () => {
  assert.deepEqual(move(bare, piece(1, bare), 340), { name: 'Mover · trecho 2', start: 340, at: 340, steps: [{ op: 'move', segmentId: ids[1], atFrame: 340 }] })
  const spaced = projectOperations(bare, [{ op: 'move', segmentId: ids[1], atFrame: 360 }])
  assert.deepEqual(steps(move(spaced, subjectOf(spaced, spaced.tracks[0], spaced.tracks[0].items[2]), 325)), [{ op: 'move', segmentId: ids[1], atFrame: 330 }])
  assert.match(why(move(bare, piece(1, bare), 122)), /mesmo lugar/)
})

test('with the keyboard a piece changes places with its neighbour', () => {
  assert.deepEqual(spans(bare, steps(step(bare, piece(1, bare), -1, 3))), ['2: 0-60', '1: 60-180', '3: 180-330', '4: 400-430'])
  assert.deepEqual([why(step(bare, piece(0, bare), -1, 3)), why(step(bare, piece(2, bare), 1, 3))], ['Já é o primeiro.', 'Já é o último.'])
})

test('a change of order that needs more operations than a version takes says so', () => {
  const many = (count: number): SequenceDocument => ({ ...bare, durationFrames: count * 10, segments: Array.from({ length: count }, (_, index) => ({ ...bare.segments[1], id: `s${index}`, startFrame: index * 10, endFrame: index * 10 + 10 })),
    assembly: { ...bare.assembly!, segments: Array.from({ length: count }, (_, index) => ({ ...bare.assembly!.segments[1], input: { id: `s${index}`, captions: [] }, startFrame: index * 10 })) } })
  const first: Subject = { kind: 'segment', id: 's0', start: 0, end: 10, called: 'trecho 1' }
  assert.ok(steps(move(many(46), first, 450)).length <= 50)
  assert.match(why(move(many(50), first, 490)), /trechos demais.*49/)
})

test('titles, images and animations move and change size by their own operation, with all that they had', () => {
  const title = item(document, 'titles:timed'), broll = item(document, 'broll:video'), graphic = item(document, 'graphics:overlay')
  const [{ op, ...moved }] = steps(move(document, title, title.start + 7)) as [{ op: 'put-title' } & NonNullable<NonNullable<SequenceDocument['assembly']>['titles']>[number]]
  const before = document.assembly!.titles![0]
  assert.deepEqual([op, moved], ['put-title', { ...before, startFrame: before.startFrame + 7, endFrame: before.endFrame + 7 }])
  const short = steps(trim(document, title, 'end', title.start + 2))[0] as { fadeInFrames?: number; fadeOutFrames?: number }
  assert.ok((short.fadeInFrames ?? 0) + (short.fadeOutFrames ?? 0) <= 2)
  const image = document.broll!.items[0]
  const put = steps(move(document, broll, broll.start + 5))[0]
  assert.deepEqual(put, { op: 'put-broll', id: image.id, assetId: image.asset.id, startFrame: broll.start + 5, endFrame: broll.end + 5, creditsConfirmed: true, ...(image.picture && { picture: image.picture }) })
  const animation = document.graphics!.items[0]
  assert.equal((steps(move(document, graphic, graphic.start + 3))[0] as { fromFrame: number }).fromFrame, animation.fromFrame)
  assert.match(why(trim(document, graphic, 'end', graphic.end - 5)), /desenhada de novo/)
  for (const answer of [move(document, title, title.start + 7), move(document, broll, broll.start + 5), trim(document, broll, 'start', broll.start + 9)]) assert.match((answer as { name: string }).name, /^(Mover|Aparar o começo) · (título|B-roll) «/)
})

test('two images are never one over the other: the second leans on the first', () => {
  const [first] = document.broll!.items
  const two = { ...document, broll: { ...document.broll!, items: [first, { ...first, id: 'second', startFrame: 200, endFrame: 240 }] } }
  const second: Subject = { kind: 'broll', id: 'second', start: 200, end: 240, called: '' }
  assert.equal((move(two, second, first.startFrame + 30) as { start: number }).start, first.endFrame)
})

test('captions, music and the title of a piece say where they are changed', () => {
  assert.match(why(move(document, item(document, 'captions'), 0)), /anda com a fala/)
  assert.match(why(remove(document, item(document, 'finish:titles'))), /Título do trecho/)
  assert.equal(steps(remove(document, item(document, 'captions')))[0].op, 'delete-caption')
  const music = document.tracks.find(track => track.kind === 'music')!
  assert.deepEqual(steps(remove(document, subjectOf(document, music, music.items[0]))), [{ op: 'delete-music' }])
})

test('the magnet holds at the line, the cuts and the words, and lets go out of its reach', () => {
  const at = document.segments[1].sourceStartSeconds
  const words = [{ startSeconds: at + .51, endSeconds: at + .99 }]
  const marks = marksOf(bare, 77, words)
  for (const mark of [0, 77, 120, 120 + 15, 120 + 30, 180, 330, 450]) assert.ok(marks.includes(mark), `${mark}`)
  assert.ok(!marksOf(bare, null, words, [ids[1]]).includes(135))
  assert.deepEqual(hold([118, 60], marks, 5), { by: 2, mark: 120 })
  assert.deepEqual(hold([58, 118], marks, 1), null)
  assert.deepEqual(hold([100, 181], marks, 4), { by: -1, mark: 180 })
  // Outside the piece it holds at the words that are about to come in. The pieces beside go with the edge, unless they stay where they are.
  const near = [{ startSeconds: at - .51, endSeconds: at - .2 }, { startSeconds: at + 2.21, endSeconds: at + 2.5 }]
  assert.deepEqual(marksBeyond(bare, ids[1], 'start', 77, near, false), [104, 114])
  assert.deepEqual(marksBeyond(bare, ids[1], 'end', 200, near, false), [186, 195, 200])
  assert.deepEqual(marksBeyond(bare, ids[1], 'end', null, near, true), [186, 195, 330, 400, 430])
})
