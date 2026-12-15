/**
 * Entry of the renderer bundle (dist/runtime/runtime.js, IIFE).
 *
 * The host page defines window.__clipforgeBoot BEFORE this script runs
 * (Page.addScriptToEvaluateOnNewDocument in the renderer); this script then
 * defines window.__clipforge synchronously, as the runtime contract requires.
 */
import { brands } from '../brand/index.ts';
import { components } from '../catalog/components.ts';
import { installLintHooks } from '../lint/install.ts';
import { installBrowserRuntime } from '../runtime/browser.tsx';

const container = document.getElementById('root');
if (!container) throw new Error('runtime.boot_missing: elemento #root ausente na página');

const brandColors = Object.fromEntries(brands.map((brand) => [brand.id, brand.colors]));
window.__clipforge = installBrowserRuntime(window, { components, brandColors, container });
// Lint hooks for the renderer's lint profile (src/lint/install.ts); inert unless called.
const bootComposition = window.__clipforgeBoot?.composition;
installLintHooks(window, bootComposition && Array.isArray(bootComposition.scenes) ? bootComposition : null);
