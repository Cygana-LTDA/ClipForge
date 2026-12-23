import assert from 'node:assert/strict'
import test from 'node:test'
import { blankComposition, exampleComposition, upgradeComposition, withFormat } from '../src/motion/defaults.ts'
import type { Composition } from '../src/motion/types.ts'

test('every new carousel is born with the requested colors in the MP4', () => {
  for (const create of [blankComposition, exampleComposition])
    for (const format of ['9:16', '4:5', '1:1'] as const) assert.equal(create(format).color, 'bt709')
})

test('editing an earlier document never adds the field, and editing a new one keeps it', () => {
  const old: Composition = { contract: 'clipforge.motion-document', version: 1, durationFrames: 30, background: '#111111', layers: [] }
  assert.equal('color' in upgradeComposition(withFormat(old, '4:5')), false)
  assert.equal(upgradeComposition(withFormat({ ...old, color: 'bt709' }, '1:1')).color, 'bt709')
})
