import assert from 'node:assert/strict'
import test from 'node:test'
import { anchorLink, placeOf } from '../src/editing/desk/deskArea.ts'

const page = 'http://127.0.0.1:5173/editing/11111111-1111-4111-8111-111111111111'
const at = (rest: string) => { const { area, cuts, tool, check } = placeOf(page + rest); return [area, area === 'cuts' ? cuts : tool ?? check] }

test('the links that people already have open where their subject is now', () => {
  assert.deepEqual(at(''), ['edit', undefined])
  assert.deepEqual(at('?sequenceRevision=a#editing-sequence'), ['edit', undefined])
  assert.deepEqual(at('#editing-transcription'), ['edit', 'transcript'])
  assert.deepEqual(at('#editing-renders'), ['cuts', 'renders'])
  assert.deepEqual(at('#editing-candidates'), ['cuts', 'candidates'])
  assert.deepEqual(at('#editing-cut'), ['cuts', 'new-cut'])
  assert.deepEqual(at('#editing-color'), ['color', undefined])
  assert.deepEqual(at('?sequenceRevision=a&sequenceReview=b#editing-sequence'), ['review', undefined])
  assert.deepEqual(at('?sequenceRevision=a&sequenceReview=b'), ['review', undefined])
  assert.deepEqual(at('?sequenceRevision=a&sequenceReview=b&sequenceAlert=c#editing-sequence-alert'), ['review', undefined])
  assert.deepEqual(at('?sequenceRevision=a&contextStart=0&contextEnd=90#sequence-review-context'), ['review', 'context'])
})

test('changing areas keeps the version, and leaves the result of the review behind', () => {
  const review = page + '?sequenceRevision=a&sequenceReview=b&sequenceAlert=c#editing-sequence-alert'
  assert.equal(anchorLink(review, 'editing-sequence'), page + '?sequenceRevision=a#editing-sequence')
  assert.deepEqual(placeOf(anchorLink(review, 'editing-sequence')).area, 'edit')
  assert.equal(anchorLink(review, 'editing-review', true), page + '?sequenceRevision=a&sequenceReview=b&sequenceAlert=c#editing-review')
})
