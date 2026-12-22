import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { describeAsset, refusalReasons, toBoot } from '../src/animation/playerAssets.ts'

const absolute = (path: string) => 'http://api.test' + path
const animation = JSON.parse(readFileSync(new URL('../../animation/examples/assets/placeholder-check.json', import.meta.url), 'utf8'))

test('a Lottie reaches the Player with its parsed animation, and the other kinds without one', () => {
  const boot = toBoot({
    extractedFrames: 2,
    assets: {
      check: { kind: 'lottie', url: '/api/a/content', frames: null, data: animation },
      photo: { kind: 'image', url: '/api/b/content', frames: null, data: null },
      clip: { kind: 'video', url: '/api/c/content', frames: { urlPattern: '/api/c/frames/f-%06d.jpg', count: 2, fps: 30 } },
    },
  }, absolute)
  assert.deepEqual(boot, {
    check: { kind: 'lottie', url: 'http://api.test/api/a/content', data: animation },
    photo: { kind: 'image', url: 'http://api.test/api/b/content' },
    clip: { kind: 'video', url: 'http://api.test/api/c/content', frames: { urlPattern: 'http://api.test/api/c/frames/f-%06d.jpg', count: 2, fps: 30 } },
  })
})

test('the picker shows size and duration of a Lottie and of a video', () => {
  const base = { assetId: '1', projectId: '2', mediaType: '', sha256: '', createdAt: '', url: '' }
  assert.equal(describeAsset({ ...base, kind: 'lottie', fileName: 'check.json', bytes: 1500, video: null, lottie: { width: 200, height: 100, frameRate: 60, frames: 90 } }),
    'check.json (lottie · 200×100 · 1,5 s · 2 KB)')
  assert.equal(describeAsset({ ...base, kind: 'video', fileName: 'a.mp4', bytes: 3 * 1024 * 1024, video: { width: 1920, height: 1080, durationSeconds: null }, lottie: null }),
    'a.mp4 (video · 1920×1080 · 3,0 MB)')
  // An API older than the `lottie` field leaves it out.
  assert.equal(describeAsset({ ...base, kind: 'image', fileName: 'a.png', bytes: 10, video: null }), 'a.png (image · 1 KB)')
})

test('refusal reasons keep path, message and hint once, and survive a body without them', () => {
  const issue = { severity: 'error', code: 'lottie.expression', path: '/layers/0/ks/o/x', message: 'expressão não é aceita', hint: 'exporte sem expressões' }
  assert.deepEqual(refusalReasons([issue, issue, { path: 3, message: 'sem caminho' }, { path: '/x' }, null]), [
    { path: '/layers/0/ks/o/x', message: 'expressão não é aceita', hint: 'exporte sem expressões' },
    { path: '', message: 'sem caminho' },
  ])
  assert.deepEqual(refusalReasons(undefined), [])
  // A single reason the message already tells is not repeated; with two, both are listed.
  const one = { path: '/a', message: 'motivo um' }
  assert.deepEqual(refusalReasons([one], 'recusado: "/a": motivo um'), [])
  assert.equal(refusalReasons([one, { path: '/b', message: 'motivo dois' }], 'recusado: "/a": motivo um').length, 2)
})
