import assert from 'node:assert/strict'
import { globSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import test from 'node:test'

const root = fileURLToPath(new URL('../src/', import.meta.url))
const withoutComments = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, '')

test('the Studio stage drops the app rules without undoing SVG attributes', () => {
  const css = withoutComments(readFileSync(root + 'animation/animation.css', 'utf8'))
  assert.match(css, /\.animation-stage-host \*::after \{ all: revert-layer; \}/)
  assert.doesNotMatch(css, /all:\s*revert\s*;/)
})

test('no stylesheet of the app uses cascade layers, which would survive revert-layer', () => {
  const files = globSync('**/*.css', { cwd: root })
  assert.ok(files.length > 1)
  for (const file of files) assert.doesNotMatch(withoutComments(readFileSync(root + file, 'utf8')), /@layer|layer\(/, file)
})
