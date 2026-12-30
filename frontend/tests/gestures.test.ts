import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { projectOperations } from '../src/sequence/base/projectOperations.ts'
import { mostOperations } from '../src/sequence/base/sequenceAssembly.ts'
import type { Cue, Operation, SequenceDocument, TrackItem } from '../src/sequence/base/sequenceAssembly.ts'
import { move, overtaken, remove, split, step, subjectOf, trim, trimAtLine } from '../src/sequence/timeline/gestures.ts'
import type { Answer, Edge, Lengths, Subject } from '../src/sequence/timeline/gestures.ts'
import { hold, marksBeyond, marksOf } from '../src/sequence/timeline/magnet.ts'

// The version of the examples: the pieces 1 [0, 120), 2 [120, 180) and 3 [180, 330) in a row, and 4 [400, 430) on another layer.
const { document, maxOperations } = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/gestures.json', import.meta.url), 'utf8')) as { document: SequenceDocument; maxOperations: number }
const bare: SequenceDocument = { ...document, broll: undefined, graphics: undefined, assembly: { ...document.assembly!, titles: undefined, music: undefined } }
const ids = document.segments.map(segment => segment.id)
const item = (of: SequenceDocument, trackId: string, index = 0, lengths?: Lengths) => {
  const track = of.tracks.find(track => track.id === trackId)!
  return subjectOf(of, track, track.items[index] as TrackItem, lengths)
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

test('the longest change of order, of fifty pieces with fades, is one version, and one that would not fit says so', () => {
  const fade = { inFrames: 3, outFrames: 3 }
  const many = (count: number): SequenceDocument => ({ ...bare, durationFrames: count * 10, segments: Array.from({ length: count }, (_, index) => ({ ...bare.segments[1], id: `s${index}`, startFrame: index * 10, endFrame: index * 10 + 10 })),
    assembly: { ...bare.assembly!, segments: Array.from({ length: count }, (_, index) => ({ ...bare.assembly!.segments[1], video: { trackId: 'video', fade }, audio: { trackId: 'audio', fade }, input: { id: `s${index}`, captions: [] }, startFrame: index * 10 })) } })
  const first: Subject = { kind: 'segment', id: 's0', start: 0, end: 10, called: 'trecho 1' }
  const all = move(many(50), first, 490)
  assert.equal(steps(all).length, 56)
  assert.equal(projectOperations(many(50), steps(all)).segments.at(-1)!.id, 's0')
  assert.match(why(move(many(62), first, 610)), /trechos demais.*61/)
  // The API counts them too, and refuses the whole version when the two numbers are not the same.
  assert.equal(mostOperations, maxOperations)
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
  for (const answer of [move(document, title, title.start + 7), move(document, broll, broll.start + 5), trim(document, broll, 'start', broll.start + 9)]) assert.match((answer as { name: string }).name, /^(Mover|Aparar o começo) · (título|B-roll) «/)
})

test('two images are never one over the other: the second leans on the first', () => {
  const [first] = document.broll!.items
  const two = { ...document, broll: { ...document.broll!, items: [first, { ...first, id: 'second', startFrame: 200, endFrame: 240 }] } }
  const second: Subject = { kind: 'broll', id: 'second', start: 200, end: 240, called: '' }
  assert.equal((move(two, second, first.startFrame + 30) as { start: number }).start, first.endFrame)
})

/** Where an edge of something is taken, in frames, and why it stopped there. */
const pulled = (of: SequenceDocument, subject: Subject, edge: Edge, to: number) => {
  const answer = trim(of, subject, edge, to)
  return 'why' in answer ? answer : { ...answer, step: answer.steps[0] as Operation & Record<string, unknown> }
}

test('the music begins and ends where the hand leaves it, and what is heard stays in its place', () => {
  const bed = { assetId: 'm', startFrame: 90, endFrame: 300, fromSeconds: 2, gainDb: -18, fadeInFrames: 15, fadeOutFrames: 45, duckDb: 9 }
  const under = (more: Partial<typeof bed & { loop: boolean }> = {}) => {
    const music = { ...bed, ...more }
    const of: SequenceDocument = { ...document, assembly: { ...document.assembly!, music }, tracks: document.tracks.map(track => track.kind === 'music' ? { ...track, items: [{ ...track.items[0], start: music.startFrame, end: music.endFrame }] } : track) }
    // The file has 12 s.
    return [of, item(of, 'music:bed', 0, { music: 12 * 48_000 })] as const
  }
  const put = (answer: Answer) => { const [{ op, ...music }] = steps(answer) as [{ op: string }]; assert.equal(op, 'put-music'); return music }
  // By the middle: only the place.
  assert.deepEqual([put(move(...under(), 120)), put(move(...under(), 900))], [{ ...bed, startFrame: 120, endFrame: 330 }, { ...bed, startFrame: 240, endFrame: 450 }])
  // By the start: the file enters as much later, to the sample. By the end, only the end.
  assert.deepEqual(put(pulled(...under(), 'start', 100) as Answer), { ...bed, startFrame: 100, fromSeconds: 2.33333 })
  assert.equal(Math.round(2.33333 * 48_000), 96_000 + 10 * 1600)
  assert.deepEqual(put(pulled(...under(), 'end', 200) as Answer), { ...bed, endFrame: 200 })
  assert.deepEqual(put(pulled(...under(), 'end', 110) as Answer), { ...bed, endFrame: 110, fadeOutFrames: 5 })
  // Not past the file on either side, nor past the video.
  const [start, end] = [pulled(...under(), 'start', 0), pulled(...under(), 'end', 440)] as (Answer & { warns?: string })[]
  assert.deepEqual([put(start), put(end)], [{ ...bed, startFrame: 30, fromSeconds: 0 }, { ...bed, endFrame: 390 }])
  assert.match(start.warns!, /arquivo da música começa aqui/)
  assert.match(end.warns!, /acaba aqui.*Repetir/)
  assert.deepEqual(put(pulled(...under({ loop: true }), 'end', 900) as Answer), { ...bed, loop: true, endFrame: 450 })
  // One that repeats goes back to where it enters: past its first turn the person has to listen again.
  const turned = pulled(...under({ loop: true, endFrame: 450, fromSeconds: 8 }), 'start', 90 + 150) as Answer & { warns?: string }
  assert.deepEqual([(put(turned) as typeof bed).fromSeconds, /repete/.test(turned.warns!)], [9, true])
  // With less than a second left of a turn, which the contract does not take, it enters where it always did, and says that too. With a second, it goes on.
  const late = (frames: number) => { const answer = pulled(...under({ loop: true, endFrame: 450, fromSeconds: 8 }), 'start', 90 + frames) as Answer & { warns?: string }; return [(put(answer) as typeof bed).fromSeconds, answer.warns ?? ''] as const }
  assert.deepEqual([late(90)[0], late(91)[0], late(120)], [11, 8, [8, '']])
  assert.match(late(91)[1], /menos de 1 segundo.*mudou de lugar/)
  // One that goes to the end of the video goes on to the end.
  assert.deepEqual(put(move(...under({ startFrame: 150, endFrame: 450 }), 200)), { ...bed, startFrame: 200, endFrame: 450 })
  assert.deepEqual(put(move(...under({ startFrame: 150, endFrame: 450 }), 0)), { ...bed, startFrame: 0, endFrame: 300 })
  assert.match(why(trim(document, item(document, 'music:bed'), 'start', 30)), /ler o tamanho do arquivo/)
})

/** The first piece, of [0, 120), with these captions. */
const captioned = (captions: Cue[]) => {
  const of: SequenceDocument = { ...bare, assembly: { ...bare.assembly!, segments: bare.assembly!.segments.map((entry, index) => index ? entry : { ...entry, input: { ...entry.input, captions } }) } }
  // The projection writes the lane from the seconds, as the server does.
  const [cue] = captions
  const seen = projectOperations({ ...of, tracks: of.tracks.map(track => track.id === 'captions' ? { ...track, items: [] } : track) }, [{ op: 'put-caption', segmentId: ids[0], cueId: cue.id, text: cue.text, fromFrame: Math.floor(cue.startSeconds * 30 + 1e-6), toFrame: Math.ceil(cue.endSeconds * 30 - 1e-6) }])
  return (id: string) => [seen, item(seen, 'captions', seen.tracks.find(track => track.id === 'captions')!.items.findIndex(item => item.id.endsWith(`:caption:${id}`)))] as const
}

test('a caption changes its time inside its piece, and never over another one', () => {
  const of = captioned([{ id: 'um', startSeconds: .5, endSeconds: 1.5, text: 'Primeira\nfala', position: { x: 1, y: 2 } }, { id: 'dois', startSeconds: 2, endSeconds: 3.5, text: 'Segunda fala' }])
  const time = (answer: Answer) => { const [step] = steps(answer) as [{ fromFrame: number; toFrame: number }]; return [step.fromFrame, step.toFrame] }
  assert.deepEqual(steps(trim(...of('um'), 'end', 40)), [{ op: 'put-caption', segmentId: ids[0], cueId: 'um', text: 'Primeira\nfala', fromFrame: 15, toFrame: 40 }])
  assert.deepEqual([time(trim(...of('um'), 'start', 5)), time(trim(...of('um'), 'end', 90)), time(trim(...of('dois'), 'start', 20)), time(trim(...of('dois'), 'end', 200))], [[5, 45], [15, 60], [45, 105], [60, 120]])
  assert.match((trim(...of('um'), 'end', 90) as { warns: string }).warns, /Outra legenda começa aqui/)
  assert.match((trim(...of('dois'), 'end', 200) as { warns: string }).warns, /trecho termina aqui.*não sai/)
  assert.deepEqual([time(move(...of('um'), 22)), time(move(...of('um'), 40)), time(move(...of('dois'), 110))], [[22, 52], [30, 60], [75, 120]])
  // Between the two there is no room for it, and after the other one there is.
  const short = captioned([{ id: 'um', startSeconds: 0, endSeconds: .5, text: 'a' }, { id: 'dois', startSeconds: 1, endSeconds: 2, text: 'b' }])
  assert.deepEqual(time(move(...short('um'), 70)), [70, 85])
  // What the screen shows with it is what the server will say: the same text, the same place, the other one untouched.
  const [seen, subject] = of('um')
  const after = projectOperations(seen, steps(trim(seen, subject, 'end', 40)))
  assert.deepEqual(after.assembly!.segments[0].input.captions[0], { id: 'um', startSeconds: .5, endSeconds: 40 / 30, text: 'Primeira\nfala', position: { x: 1, y: 2 } })
})

test('a caption made of what was said never leaves a word out, and says which one stopped it', () => {
  const said = (index: number, startSeconds: number, endSeconds: number, text: string) => ({ index, startSeconds, endSeconds, text })
  const of = captioned([
    { id: 'w1', startSeconds: .5, endSeconds: 2, text: 'olha isso', words: [said(1, .7, 1, 'olha'), said(2, 1, 1.52, 'isso')] },
    // As the server makes them when two words overlap: the block ends where the next one begins, before its own last word does.
    { id: 'w2', startSeconds: 2, endSeconds: 3, text: 'aqui', words: [said(3, 2, 3.05, 'aqui')] }, { id: 'w3', startSeconds: 3, endSeconds: 3.6, text: 'ó', words: [said(4, 3, 3.6, 'ó')] }])
  const at = (answer: Answer) => { const [{ fromFrame, toFrame }] = steps(answer) as [{ fromFrame: number; toFrame: number }]; return [fromFrame, toFrame, (answer as { warns?: string }).warns ?? ''] }
  const [start, end] = [at(trim(...of('w1'), 'start', 30)), at(trim(...of('w1'), 'end', 20))]
  assert.deepEqual([start.slice(0, 2), end.slice(0, 2)], [[21, 60], [15, 46]])
  assert.match(String(start[2]), /palavra «olha» começa aqui.*não pode deixar palavra de fora/)
  assert.match(String(end[2]), /palavra «isso» termina aqui/)
  // Carried, it goes back until its last word is at its end, and forward it has the next one beside it.
  assert.deepEqual(at(move(...of('w1'), 0)).slice(0, 2), [1, 46])
  assert.match(why(move(...of('w1'), 100)), /não pode deixar palavra de fora/)
  assert.match(why(move(...of('w2'), 70)), /não pode deixar palavra de fora/)
  assert.match(why(trim(...of('w2'), 'start', 62)), /«aqui» começa aqui/)
  // Going back, it takes along the frame of its last word that the next one covers, or the server would refuse it.
  assert.deepEqual(at(trim(...captioned([{ id: 'w2', startSeconds: 2, endSeconds: 3, text: 'aqui', words: [said(3, 2, 3.05, 'aqui')] }, { id: 'w3', startSeconds: 3, endSeconds: 3.6, text: 'ó', words: [said(4, 3, 3.6, 'ó')] }])('w2'), 'start', 50)), [50, 92, ''])
})

test('an animation changes size inside what was saved, and asks to be drawn for it', () => {
  const [one] = document.graphics!.items
  const known = (of: SequenceDocument, frames?: number) => item(of, 'graphics:overlay', 0, { animations: new Map(frames ? [[one.animationRevisionId, frames]] : []) })
  // It uses [10, 70) of the animation at [60, 120).
  const size = (answer: Answer) => { const [{ fromFrame, toFrame, startFrame }] = steps(answer) as [{ fromFrame: number; toFrame: number; startFrame: number }]; assert.equal((answer as { draws?: boolean }).draws, true); return [fromFrame, toFrame, startFrame] }
  assert.deepEqual([size(trim(document, known(document, 100), 'end', 110)), size(trim(document, known(document, 100), 'start', 75))], [[10, 60, 60], [25, 70, 75]])
  const [start, end] = [trim(document, known(document, 100), 'start', 20), trim(document, known(document, 100), 'end', 400)] as (Answer & { warns: string })[]
  assert.deepEqual([size(start), size(end)], [[0, 70, 50], [10, 100, 60]])
  for (const answer of [start, end]) assert.match(answer.warns, /animação gravada (começa|termina) aqui/)
  // Another one beside it, and one whose length nobody knows yet.
  const two = { ...document, graphics: { ...document.graphics!, items: [one, { ...one, id: 'other', startFrame: 130, endFrame: 190 }] } }
  assert.deepEqual(size(trim(two, known(two, 300), 'end', 160)), [10, 80, 60])
  assert.match(why(trim(document, known(document), 'end', 160)), /ler o tamanho da animação/)
  assert.deepEqual(size(trim(document, known(document), 'end', 100)), [10, 50, 60])
  assert.equal((move(document, known(document, 100), 200) as { draws?: boolean }).draws, undefined)
  // Ready after the person went on working: it only goes in when it is still about what is there.
  const [step] = steps(end) as [Operation & { op: 'put-graphics' }]
  const after = (steps: Operation[]) => overtaken(projectOperations(document, steps), { before: one, step })
  assert.equal(after([{ op: 'delete-broll', id: document.broll!.items[0].id }]), '')
  assert.match(after([{ op: 'delete-graphics', id: one.id }]), /saiu do vídeo/)
  assert.match(after([{ ...step, toFrame: 70, startFrame: 80, fromFrame: 10 }]), /mudou enquanto/)
  assert.match(after([{ op: 'delete', segmentId: ids[2], gap: 'close' }, { op: 'delete', segmentId: ids[1], gap: 'close' }, { op: 'delete', segmentId: ids[0], gap: 'close' }]), /não cabe mais/)
})

test('what cannot be carried or deleted by itself says where it is changed', () => {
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
