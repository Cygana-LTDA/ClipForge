import { createHash } from 'node:crypto'
import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { build } from 'vite'
import type { BuiltPage } from './pageBundle'

/**
 * Builds one page of tests/pages, as the app is built, into a file. A program of its own: what the build takes of memory (some 250 MB) goes away with it,
 * and not only when the tests that asked for the page end.
 */
const [entry, target] = process.argv.slice(2)
const root = fileURLToPath(new URL('../..', import.meta.url))
const built = await build({
  root, configFile: false, logLevel: 'silent', plugins: [react()], define: { 'process.env.NODE_ENV': '"production"' },
  build: { write: false, minify: false, cssMinify: false, rollupOptions: { input: join(root, 'tests', 'pages', entry), output: { format: 'iife' } } },
})
const files = (Array.isArray(built) ? built : [built]).flatMap(result => ('output' in result ? result.output : []))
const read = [...new Set(files.flatMap(file => (file.type === 'chunk' ? file.moduleIds : [])).map(id => id.replace(/^\0/, '').split('?')[0]).filter(path => existsSync(path)))]
const texts = read.map(path => readFileSync(path))
const page: BuiltPage = {
  code: files.flatMap(file => (file.type === 'chunk' ? [file.code] : [])).join('\n'),
  css: files.flatMap(file => (file.type === 'asset' && file.fileName.endsWith('.css') ? [String(file.source)] : [])).join('\n'),
  // A list of files that is made by looking in a folder changes without any of these changing.
  read: texts.some(text => text.includes('import.meta.glob(')) ? null : read.map((path, index) => [path, createHash('sha256').update(texts[index]).digest('hex')]),
}
writeFileSync(`${target}.${process.pid}`, JSON.stringify(page))
// Whoever waits for this page reads the old one again and again, and Windows does not put a file in the place of one that is open.
for (let left = 200; ; left--) {
  try { renameSync(`${target}.${process.pid}`, target); break } catch (error) {
    if (!left || (error as NodeJS.ErrnoException).code === 'ENOENT') throw error
    await new Promise(resolve => setTimeout(resolve, 25))
  }
}
