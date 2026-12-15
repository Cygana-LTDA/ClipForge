import type { ManifestBrand } from '@clipforge/animation'

/**
 * Brand fonts for the Player, loaded the way the runtime loads them: one
 * FontFace per manifest font, registered before the first frame is drawn, with
 * no fallback family. The files come from the brand kits in the repository
 * (the same paths the manifest declares and the renderer reads over file://),
 * bundled by Vite; nothing is fetched from outside the app.
 *
 * Each file's SHA-256 is checked against the manifest before it is used, so the
 * Player never draws with a font the renderer would refuse.
 */

// Keys are relative to this file; the manifest `file` is relative to the repo root.
// The second pattern is the engine's own fonts (Caveat, JetBrains Mono: animation/fonts/<family>/).
const kitFonts = import.meta.glob(['../../../skills/*/brands/*/fonts/*.{ttf,otf,woff,woff2}', '../../../animation/fonts/*/*.{ttf,otf,woff,woff2}'], {
  query: '?url',
  import: 'default',
}) as Record<string, () => Promise<string>>
const repoPrefix = '../../../'

export type FontTokens = Record<string, string>

const loaded = new Map<string, Promise<void>>()

async function sha256Hex(bytes: ArrayBuffer) {
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('')
}

function loadFace(font: ManifestBrand['fonts'][number]): Promise<void> {
  const key = font.family + '|' + font.sha256 + '|' + font.style
  const existing = loaded.get(key)
  if (existing) return existing
  const task = (async () => {
    const loader = kitFonts[repoPrefix + font.file]
    if (!loader) throw new Error('runtime.font_load_failed: ' + font.file + ' não está entre as fontes que o Studio empacota (skills/*/brands/*/fonts e animation/fonts).')
    const response = await fetch(await loader())
    if (!response.ok) throw new Error('runtime.font_load_failed: ' + font.file + ' respondeu ' + response.status + '.')
    const bytes = await response.arrayBuffer()
    const actual = await sha256Hex(bytes)
    if (actual !== font.sha256.toLowerCase()) {
      throw new Error('runtime.font_load_failed: ' + font.file + ' tem SHA-256 ' + actual + '; o manifesto declara ' + font.sha256 + '.')
    }
    const face = new FontFace(font.family, bytes, { weight: font.weight.min + ' ' + font.weight.max, style: font.style })
    await face.load()
    document.fonts.add(face)
  })()
  // A failed load is not cached, so "Tentar de novo" really retries.
  task.catch(() => loaded.delete(key))
  loaded.set(key, task)
  return task
}

/** Loads every font of the brand and returns token -> family, like `environmentFromBoot`. */
export async function loadBrandFonts(brand: ManifestBrand): Promise<FontTokens> {
  await Promise.all(brand.fonts.map(loadFace))
  return Object.fromEntries(brand.fonts.map(font => [font.token, font.family]))
}
