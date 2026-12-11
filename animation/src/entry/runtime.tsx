/**
 * Entry of the renderer bundle (dist/runtime/runtime.js, IIFE).
 *
 * The host page defines window.__clipforgeBoot BEFORE this script runs
 * (Page.addScriptToEvaluateOnNewDocument in the renderer); this script then
 * defines window.__clipforge synchronously, as the runtime contract requires.
 */
import { brands } from '../brand/index.ts';
import { components } from '../catalog/components.ts';
import { installBrowserRuntime } from '../runtime/browser.tsx';

const container = document.getElementById('root');
if (!container) throw new Error('runtime.boot_missing: elemento #root ausente na página');

const brandColors = Object.fromEntries(brands.map((brand) => [brand.id, brand.colors]));
window.__clipforge = installBrowserRuntime(window, { components, brandColors, container });
