import assert from 'node:assert/strict'
import { registerHooks } from 'node:module'
import test from 'node:test'
import type { ResolvedComposition } from '../../animation/src/composition/types.ts'

// The Studio reaches the engine by a bundler alias whose entry brings React components, which Node does not read. The two
// checks come from the same modules that entry exports.
const entry = ['templates/static-checks.ts', 'lint/transition.ts']
  .map(file => `export * from ${JSON.stringify(new URL('../../animation/src/' + file, import.meta.url).href)};`).join('')
registerHooks({
  resolve: (specifier, context, next) => specifier === '@clipforge/animation'
    ? { url: 'data:text/javascript,' + encodeURIComponent(entry), shortCircuit: true }
    : next(specifier, context),
})
const { compositionIssues } = await import('../src/animation/compositionIssues.ts')

const scene = (startFrame: number, transition: object, layers: object[]) => ({
  id: String(startFrame), name: 'c', kind: 'layers', startFrame, endFrame: startFrame + 30, durationFrames: 30, timing: { durationFrames: 30 }, transition, layers,
})
// Five words fit in the 30 frames of the scene, but not in the 10 left after a fade of 20.
const text = { id: 't', element: { id: 'basic.text', version: 1 }, startFrame: 0, endFrame: 30, z: 0, props: { text: 'um dois três quatro cinco' } }
const composition = (transition: object) =>
  ({ fps: 30, words: null, scenes: [scene(0, { kind: 'cut' }, []), scene(30, transition, [text])] }) as unknown as ResolvedComposition

test('the Studio lists what a transition hides, as a warning at the layer', () => {
  const issues = compositionIssues(composition({ kind: 'fade', durationFrames: 20, curve: 'linear' }))
  assert.deepEqual(issues.map(({ severity, code, path }) => [severity, code, path]), [['warning', 'lint.transition.reading_time', '/scenes/1/layers/0/props']])
  assert.ok(issues[0].message && issues[0].hint)
  assert.deepEqual(compositionIssues(composition({ kind: 'cut' })), [])
})
