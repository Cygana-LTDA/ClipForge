import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { DEFAULT_FRAME_FORMAT, FRAME_FORMAT_CONTRACT, FRAME_FORMAT_VERSION, FRAME_FORMATS, frameFormat } from '../src/shared/frameFormats.ts'

test('the frontend reads the shared formats, the same as formats/formats.json', () => {
  const file: unknown = JSON.parse(readFileSync(new URL('../../formats/formats.json', import.meta.url), 'utf8'))
  assert.deepEqual({ contract: FRAME_FORMAT_CONTRACT, version: FRAME_FORMAT_VERSION, default: DEFAULT_FRAME_FORMAT, formats: FRAME_FORMATS }, file)
  assert.equal(frameFormat().name, 'vertical')
})
