import assert from 'node:assert/strict'
import test from 'node:test'
import { heardWords, nextPendingAfter } from '../src/editing/ad/adListening.ts'
import { adTimeline } from '../src/editing/ad/adLanes.ts'
import type { ListeningItem, VerticalAdDetail } from '../src/editing/ad/adApi.ts'

const ad = (more: object = {}) => ({
  takes: [{ id: 'R1', out: .3, outEnd: 3.1, text: 'Seu cliente|chama no *sábado?' }, { id: 'R2', out: 3.1, outEnd: 5.9, text: null }],
  timeline: { intro: .3, endCard: 5.9, total: 7 }, music: null, ...more,
}) as unknown as VerticalAdDetail
const item = (id: string, start: number, end: number, pending = true) => ({ id, start, end, pending, expected: id }) as unknown as ListeningItem
const turning = (dropOn: string | null) => adTimeline(ad({ music: { file: 'musicas/calma.wav', dropOn } }), []).music

test('the timeline of an ad has its takes, the text without the signs of the plan, the opening and the end card', () => {
  const line = adTimeline(ad(), [])
  assert.equal(line.total, 210)
  assert.deepEqual(line.takes.map(take => [take.id, take.start, take.end]), [['R1', 9, 93], ['R2', 93, 177]])
  assert.deepEqual(line.captions.map(caption => caption.name), ['Seu cliente chama no sábado?'])
  assert.deepEqual(line.ends.map(end => [end.name, end.start, end.end]), [['Abertura', 0, 9], ['Tela final', 177, 210]])
})

test('the turn of the music has a time only when the plan gives one: a word is known by its take', () => {
  assert.deepEqual([turning('R2')?.turn, turning('R2-0.1')?.turn, turning('end')?.turn], [93, 90, 177])
  const word = turning('R1:sábado#2+0.1')
  assert.deepEqual([word?.turn, word?.within?.id, word?.at, word?.file], [null, 'R1', '«sábado», no trecho R1', 'calma.wav'])
  for (const unknown of [null, 'R9', 'R9:oi']) assert.deepEqual([turning(unknown)?.turn, turning(unknown)?.within], [null, null])
})

test('points that meet go one under the other, and one past the end stays in sight', () => {
  const { points, rows } = adTimeline(ad(), [item('c', 3, 4), item('a', 0, 1), item('b', .5, 2), item('late', 9, 10)])
  assert.deepEqual(points.map(point => [point.id, point.row]), [['a', 0], ['b', 1], ['c', 0], ['late', 0]])
  assert.equal(rows, 2)
  assert.deepEqual([points[3].start, points[3].end], [209, 210])
})

test('without a plan of times the length is the one of the video, and without a video there is no timeline', () => {
  const bare = ad({ timeline: undefined, takes: [{ id: 'R1', text: 'oi' }] })
  assert.deepEqual([adTimeline(bare, [item('a', 0, 1)], 4).total, adTimeline(bare, [item('a', 0, 1)], 4).points.length], [120, 1])
  assert.deepEqual([adTimeline(bare, [item('a', 0, 1)]).total, adTimeline(bare, [item('a', 0, 1)]).points.length], [0, 0])
})

test('the next to decide goes round the list, and only the words that differ are marked', () => {
  const items = [item('a', 0, 1), item('b', 1, 2, false), item('c', 2, 3)]
  assert.deepEqual([nextPendingAfter(items, 'a')?.id, nextPendingAfter(items, 'c')?.id, nextPendingAfter(items.slice(0, 2), 'a')?.id], ['c', 'a', undefined])
  const marked = (expected: string, heard: string) => heardWords(expected, heard).filter(({ differs }) => differs).map(({ word }) => word)
  assert.deepEqual(marked('Seu cliente chama no sábado?', 'seu cliente ME chama no sábado'), ['ME'])
  assert.deepEqual(marked('Peça um teste', 'Peça o teste'), ['o'])
})
