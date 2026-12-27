import assert from 'node:assert/strict'
import test from 'node:test'
import type { AnimationManifest, CatalogEntry } from '../../animation/src/manifest/types.ts'
import { formatChange, formatLabel, formatOfText, groupEntries, importFormatChange, limitLabel, manifestForFormat } from '../src/animation/documentFormat.ts'
import { clock, starterDocument } from '../src/animation/documentModel.ts'
import { frameFormat } from '../src/shared/frameFormats.ts'

const vertical = frameFormat()
const horizontal = frameFormat('horizontal')
const size = ({ width, height }: { width: number; height: number }) => ({ width, height })
const entry = (id: string, version: number, both: boolean, more: object = {}) => ({
  id, version, name: id, props: {}, durationRule: { kind: 'range', minFrames: 1, maxFrames: 900 },
  constraints: { sizes: both ? [size(vertical), size(horizontal)] : [size(vertical)] }, ...more,
}) as unknown as CatalogEntry
const manifest = (templates: CatalogEntry[], elements: CatalogEntry[]) => ({ brands: [{ id: 'pixel' }], templates, elements }) as unknown as AnimationManifest
const document = (format: { width: number; height: number }) => JSON.stringify({ version: 2, ...size(format), scenes: [] })

test('the names and the limits on screen come from the shared formats', () => {
  assert.deepEqual([vertical, horizontal].map(format => [formatLabel(format), limitLabel(format)]),
    [['Vertical (1080 × 1920)', '3 min'], ['Horizontal (1920 × 1080)', '20 min']])
})

test('an animation keeps the format it opened with, and one without a revision is vertical', () => {
  assert.equal(formatOfText(document(horizontal)).name, 'horizontal')
  for (const text of ['', 'null', '{', document(vertical), '{"width":100,"height":100}']) assert.equal(formatOfText(text).name, 'vertical', text)
})

test('a document or an import file of the other format is refused with the way out; a half-typed one is left to the validator', () => {
  assert.match(formatChange(size(horizontal), vertical) ?? '', /não muda depois de criado.*crie uma nova animação/)
  assert.ok(formatChange(size(vertical), horizontal))
  for (const doc of [size(vertical), { width: 192, height: 1080 }, {}, null]) assert.equal(formatChange(doc, vertical), null)
  const file = (text: string) => new TextEncoder().encode(text).buffer as ArrayBuffer
  assert.ok(importFormatChange(file(`{"document":${document(horizontal)}}`), vertical))
  assert.equal(importFormatChange(file(`{"document":${document(horizontal)}}`), horizontal), null)
  assert.equal(importFormatChange(file('not json'), vertical), null)
})

test('what cannot be used lying down stays in the list, by its reason', () => {
  const ids = (list: CatalogEntry[]) => list.map(item => item.id + '@' + item.version)
  const entries = [entry('data', 1, false), entry('data', 2, true), entry('story', 1, false)]
  const groups = groupEntries(entries, horizontal)
  assert.deepEqual([ids(groups.available), ids(groups.olderVersion), ids(groups.otherScreen)], [['data@2'], ['data@1'], ['story@1']])
  assert.deepEqual(ids(groupEntries(entries, vertical).available), ['data@1', 'data@2', 'story@1'])
})

test('the horizontal sees its own duration rule and the vertical the same catalogue as always', () => {
  const rule = { kind: 'range', minFrames: 1, maxFrames: 36_000 }
  const catalog = manifest([], [entry('ground', 1, true, { formats: { horizontal: { durationRule: rule } } })])
  assert.deepEqual(manifestForFormat(catalog, horizontal).elements[0].durationRule, rule)
  assert.equal(manifestForFormat(catalog, vertical), catalog)
})

test('the first document starts on a piece that has the screen of the format', () => {
  const read = (catalog: AnimationManifest, format = vertical) => JSON.parse(starterDocument(catalog, format)) as { width: number; height: number; scenes: { kind: string; template?: { id: string } }[] }
  const elements = [entry('basic.solid', 1, true)]
  const verticalOnly = manifest([entry('basic.title-card', 1, false), entry('maps', 1, true)], elements)
  assert.equal(read(verticalOnly).scenes[0].template?.id, 'basic.title-card')
  const lying = read(verticalOnly, horizontal)
  assert.deepEqual([size(lying), lying.scenes[0].kind], [size(horizontal), 'layers'])
  assert.equal(read(manifest([entry('basic.title-card', 1, true)], elements), horizontal).scenes[0].template?.id, 'basic.title-card')
  // A catalogue built before the horizontal: no scene, and the screen refuses to create.
  assert.deepEqual(read(manifest([entry('basic.title-card', 1, false)], []), horizontal).scenes, [])
})

test('the time of a long animation shows minutes', () => {
  assert.deepEqual([clock(45, 30, false), clock(0, 30, true), clock(1799, 30, true), clock(36_000, 30, true)], ['1,50 s', '0:00,0', '0:59,9', '20:00,0'])
})
