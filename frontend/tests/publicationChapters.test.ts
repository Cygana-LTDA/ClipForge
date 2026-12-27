import assert from 'node:assert/strict'
import test from 'node:test'
import { addChapter, chapterPlaces, moveChapter } from '../src/production/publication/publicationChapters.ts'

const places = ['a', 'b', 'c', 'd'].map(id => ({ paragraphId: id, sectionTitle: `Bloco <${id}>`, excerpt: id }))
const chapter = (paragraphId: string) => ({ paragraphId, title: paragraphId })
const ids = (chapters: { paragraphId: string }[]) => chapters.map(item => item.paragraphId).join('')

test('a new chapter goes after the last one, then into the gaps, and stops when no place is left', () => {
  const first = addChapter([], places)
  assert.deepEqual(first, { chapters: [{ paragraphId: 'a', title: 'Bloco a' }], added: 'a' })
  assert.equal(ids(addChapter([chapter('b')], places).chapters), 'bc')
  assert.equal(ids(addChapter([chapter('b'), chapter('d')], places).chapters), 'abd')
  const full = places.map(place => chapter(place.paragraphId))
  assert.equal(addChapter(full, places).chapters, full)
})

test('a moved chapter keeps its title and the list keeps the script order', () => {
  const moved = moveChapter([chapter('a'), chapter('b')], places, 0, 'd')
  assert.equal(ids(moved), 'bd')
  assert.equal(moved[1].title, 'a')
  assert.equal(ids(chapterPlaces([chapter('a'), chapter('b')], places, 0)), 'acd')
})
