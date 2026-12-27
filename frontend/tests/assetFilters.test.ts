import assert from 'node:assert/strict'
import { test } from 'node:test'
import { facetChoices, facetLabel, noFilters, unsaid, visibleItems } from '../src/library/assetFilters.ts'
import type { LibraryItem } from '../src/library/assetFilters.ts'

const item = (id: string, over: Partial<LibraryItem> = {}): LibraryItem => ({
  id, module: 'm', kind: 'object', title: id, summary: '', tags: [], style: '', owner: 'livre', license: 'ClipForge', version: '', source: '',
  approved: false, hasPicture: false, withoutPicture: '', ...over,
})
const kinds = { object: 'objeto', voice: 'voz' }
const items = [
  item('a', { license: 'CC-BY-4.0, com crédito a Fulano', style: '3D' }), item('b', { license: 'CC-BY-4.0, com crédito a Beltrano' }),
  item('c', { license: 'ClipForge; partes de terceiros em X', owner: 'lotus' }), item('d', { kind: 'voice', owner: 'usuario', license: 'voz de uma pessoa' }),
]

test('the search gives the order and the filters take from it', () => {
  assert.deepEqual(visibleItems(items, noFilters, null).map(i => i.id), ['a', 'b', 'c', 'd'])
  assert.deepEqual(visibleItems(items, noFilters, ['c', 'novo', 'a']).map(i => i.id), ['c', 'a'])
  assert.deepEqual(visibleItems(items, { ...noFilters, owner: 'livre' }, ['c', 'b', 'a']).map(i => i.id), ['b', 'a'])
  assert.deepEqual(visibleItems(items, { ...noFilters, style: unsaid }, null).map(i => i.id), ['b', 'c', 'd'])
})

test('one licence is one choice, whoever the author is, and each count follows the other filters', () => {
  const count = (filters = noFilters) => facetChoices(items, filters, 'license', kinds).map(c => [c.value, c.count])
  assert.deepEqual(count(), [['CC-BY-4.0', 2], ['ClipForge', 1], ['voz de uma pessoa', 1]])
  assert.deepEqual(count({ ...noFilters, kind: 'voice' }), [['voz de uma pessoa', 1]])
  assert.deepEqual(count({ ...noFilters, kind: 'voice', license: 'ClipForge' }), [['ClipForge', 0], ['voz de uma pessoa', 1]])
  assert.deepEqual(facetChoices(items, noFilters, 'style', kinds).map(c => c.label), ['3D', 'Não dito'])
  assert.deepEqual([facetLabel('kind', 'voice', kinds), facetLabel('owner', 'lotus', kinds)], ['Voz', 'Lotus'])
})
