import { spawn } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, rmSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** `read`: every file that went into the page and its content, or null for a page that cannot be used again. */
export type BuiltPage = { code: string; css: string; read: [path: string, hash: string][] | null }

const hashOf = (content: Buffer | string) => createHash('sha256').update(content).digest('hex')
const program = fileURLToPath(new URL('./buildPage.ts', import.meta.url))
/** What changes a page without being one of its files: how it is built, and by which programs. */
const maker = () => hashOf([readFileSync(program, 'utf8'), ...['vite', '@vitejs/plugin-react'].map(name => readFileSync(fileURLToPath(new URL(`../../node_modules/${name}/package.json`, import.meta.url)), 'utf8')),
  process.env.VITE_CLIPFORGE_API_URL ?? ''].join('\n')).slice(0, 12)

/** The page that is there, when nothing that went into it changed. */
function ready(file: string): BuiltPage | null {
  try {
    const page = JSON.parse(readFileSync(file, 'utf8')) as BuiltPage
    return page.read?.every(([path, hash]) => hashOf(readFileSync(path)) === hash) ? page : null
  } catch { return null }
}

const patience = 60_000
const building = (entry: string, target: string) => new Promise<void>((resolve, reject) => {
  const child = spawn(process.execPath, [program, entry, target], { stdio: ['ignore', 'ignore', 'pipe'] })
  let said = ''
  child.stderr.on('data', (part: Buffer) => { said += part })
  const late = setTimeout(() => child.kill(), patience)
  child.once('error', reject)
  child.once('close', code => { clearTimeout(late); if (code === 0) resolve(); else reject(new Error(`A página ${entry} não foi montada${code === null ? ` em ${patience / 1000} s` : ''}. ${said}`)) })
})

/**
 * A page of tests/pages, built once for all the files of tests that open it. Each file runs in a process of its own, and seven of them open the editing
 * desk: with a build in each one, twelve kept 3.8 GB for nothing, and the browsers were left without memory. It is only used again while every file
 * that went into it has the same content.
 */
export async function pageBundle(entry: string): Promise<{ code: string; css: string }> {
  const folder = join(tmpdir(), 'clipforge-pages', hashOf(fileURLToPath(new URL('../..', import.meta.url))).slice(0, 12))
  const file = join(folder, `${entry}-${maker()}.json`), turn = `${file}.lock`
  mkdirSync(folder, { recursive: true })
  for (const end = performance.now() + patience; ;) {
    const page = ready(file)
    if (page) return page
    try { mkdirSync(turn) } catch {
      // Whoever was building may have been stopped halfway.
      try { if (Date.now() - statSync(turn).mtimeMs > patience) rmSync(turn, { recursive: true, force: true }) } catch { /* It has just finished. */ }
      if (performance.now() > end) throw new Error(`A página ${entry} está sendo montada por outro teste há mais de ${patience / 1000} s: ${turn}`)
      await new Promise(resolve => setTimeout(resolve, 50))
      continue
    }
    try {
      const made = ready(file)
      if (made) return made
      await building(entry, file)
      return JSON.parse(readFileSync(file, 'utf8')) as BuiltPage
    } finally { rmSync(turn, { recursive: true, force: true }) }
  }
}
