import assert from 'node:assert/strict'
import test from 'node:test'
import { formatBytes, intervalProblem, readClock } from '../src/shared/sourceTime.ts'

test('a time is read as a clock or as seconds, and a typing mistake is not guessed', () => {
  assert.equal(readClock('1:02:03,5'), 3723.5)
  assert.equal(readClock(' 2:30 '), 150)
  assert.equal(readClock('90.25'), 90.25)
  assert.equal(readClock(''), null)
  for (const wrong of ['1:75', '1:2:3:4', '-3', '1h', ':30']) assert.ok(Number.isNaN(readClock(wrong)), wrong)
})

test('an interval needs both ends in order, and none at all means the whole video', () => {
  assert.equal(intervalProblem('', ''), '')
  assert.equal(intervalProblem('0', '1:00'), '')
  assert.match(intervalProblem('10', ''), /início e o fim/)
  assert.match(intervalProblem('1:75', '3:00'), /segundos ou como/)
  assert.match(intervalProblem('30', '30'), /1 segundo/)
})

test('sizes use the unit that keeps them short', () => {
  assert.equal(formatBytes(532), '532 B')
  assert.equal(formatBytes(1.5 * 1024 ** 3), '1,5 GB')
})
