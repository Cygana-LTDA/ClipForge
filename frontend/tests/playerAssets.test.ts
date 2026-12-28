import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { awaitsAssets, describeAsset, referencedData, refusalReasons, toBoot } from '../src/animation/playerAssets.ts'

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

test('the Player waits for every project asset the composition uses, in any layer or template prop', () => {
  const list = ['AAAA', 'bbbb', 'cccc'].map(assetId => ({ assetId })) as unknown as Parameters<typeof awaitsAssets>[1]
  const composition = { scenes: [
    { kind: 'template', props: { media: [{ asset: 'aaaa' }], text: 'cccc de texto' } },
    { kind: 'layers', layers: [{ props: { asset: 'bbbb' } }] },
  ] } as unknown as Parameters<typeof awaitsAssets>[0]
  const boot = { kind: 'image' as const, url: '' }
  assert.equal(awaitsAssets(composition, list, {}), true)
  assert.equal(awaitsAssets(composition, list, { aaaa: boot }), true)
  assert.equal(awaitsAssets(composition, list, { AAAA: boot, bbbb: boot }), false)
  assert.equal(awaitsAssets({ scenes: [] } as unknown as Parameters<typeof awaitsAssets>[0], list, {}), false)
})

test('a scene of a template counts the layers over it: its images and its data', () => {
  const composition = { scenes: [
    { kind: 'template', props: { dataRef: 'do-template' }, layers: [{ props: { asset: 'AAAA' } }, { props: { series: [{ dataRef: 'da-camada' }] } }] },
    { kind: 'template', props: { title: 'Sem camadas' } },
    { kind: 'layers', layers: [{ props: { dataRef: 'livre' } }] },
  ] } as unknown as Parameters<typeof awaitsAssets>[0]
  const list = [{ assetId: 'aaaa' }] as unknown as Parameters<typeof awaitsAssets>[1]
  assert.equal(awaitsAssets(composition, list, {}), true, 'the Player waits for the image')
  assert.equal(awaitsAssets(composition, list, { aaaa: { kind: 'image', url: '' } }), false)
  assert.deepEqual([...referencedData(composition)].sort(), ['da-camada', 'do-template', 'livre'])
  assert.deepEqual([...referencedData(null)], [])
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
