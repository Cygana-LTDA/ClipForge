import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig, searchForWorkspaceRoot } from 'vite'

// The animation Studio (/animation) draws the Player with the same React
// components the renderer bundles, imported from the package sources
// (animation/src). The package has its own React copy in animation/node_modules:
// `dedupe` makes every import of react/react-dom resolve to the frontend's copy,
// otherwise the Player would run two React instances and hooks would break.
const animationSource = fileURLToPath(new URL('../animation/src', import.meta.url))
// Brand fonts are loaded from the brand kits (the same files the manifest
// lists and the renderer loads), never from a web font service.
const brandKits = fileURLToPath(new URL('../skills/clipforge-vertical-ad/brands', import.meta.url))
// The engine's own local fonts (Caveat, JetBrains Mono, F5) live in animation/fonts,
// outside animation/src; without this entry the dev server refuses them and the
// Player fails to load its fonts (the production build is not affected).
const animationFonts = fileURLToPath(new URL('../animation/fonts', import.meta.url))

// The carousel preview draws with the painter of the export (carousel/canvas.mjs), also outside this folder.
const carousel = fileURLToPath(new URL('../carousel', import.meta.url))

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@clipforge/animation': animationSource + '/index.ts' },
    dedupe: ['react', 'react-dom'],
  },
  server: {
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), animationSource, animationFonts, brandKits, carousel] },
  },
})
