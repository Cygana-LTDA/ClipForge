import assert from 'node:assert/strict'
import test from 'node:test'
import { frameFormat } from '../src/shared/frameFormats.ts'
import { scriptLimits, scriptTextProblem } from '../src/production/editorial/scriptLimits.ts'

test('the limits are the ones of EnglishScriptLimitsTests', () => {
  assert.deepEqual(scriptLimits(), { blocks: 80, paragraphs: 400 })
  assert.deepEqual(scriptLimits(frameFormat('vertical')), { blocks: 40, paragraphs: 200 })
})

test('the script of the longest video passes, and one block or paragraph more says the count and the limit', () => {
  const full = Array<number>(80).fill(5)
  assert.equal(scriptTextProblem('Título', full, 'free'), null)
  assert.match(scriptTextProblem('Título', [...full.slice(1), 6], 'free')!, /401 parágrafos, e o limite é 400/)
  assert.match(scriptTextProblem('Título', Array<number>(81).fill(1), 'free')!, /81 blocos, e o limite é 80/)
})

test('a missing title or an empty block is still refused', () => {
  assert.match(scriptTextProblem(' ', [1], 'free')!, /título e o texto/)
  assert.match(scriptTextProblem('Título', [], 'free')!, /título e o texto/)
  assert.match(scriptTextProblem('Título', [1, 0, 1, 1], 'blocks')!, /quatro blocos/)
})
