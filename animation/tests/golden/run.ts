// Golden frames of the example documents (opt-in: `npm run test:golden`).
//
// Suites (`--suite <name>`, default: all of them in turn):
//   data-sound     examples/data-sound-demo.json      (F2; data-sound.sequence v2 since F6, default layout safe)
//   data-sound-v1  the same document as data-sound.sequence v1 (default layout reference): the F2 hashes, unchanged
//   tech-stage     examples/tech-stage-demo.json      (F4, "Palco preto tech")
//   caption-modes  examples/caption-modes-demo.json   (F4, text.caption punch/pill/minimal/progressive)
//   keyword-pill   examples/keyword-pill-demo.json    (F5, "Pill na palavra-chave"; image and video B-roll)
//   curiosity      examples/curiosity-demo.json       (F5, "Curiosidade pt-BR")
//   story          examples/narrative-demo.json       (F5, story.* scene structures)
//   maps-compare   examples/maps-compare-demo.json    (F5, "Mapas" A = B × N, scale-compare, reveal, flag-fill)
//   maps-timeline  examples/maps-timeline-demo.json   (F5, "Mapas" territory timeline, territory-morph)
//   dev-board      examples/dev-board-demo.json       (F5, "Lousa dev": diagram, typewriter, terminal and menu elements)
//   flow-handoff   examples/flow-handoff-demo.json   (F6, «Empurra-empurra»: one stage, seven phases, lotus kit)
//   text-formula-block examples/text-formula-block-demo.json  (terms in sequence, highlight, fractions, roots, sums; KaTeX fonts)
//   gesture-<brand> examples/gesture-demo.json (three gray blocks in each kit: basic.block and the brand gestures)
//   sign-off       examples/sign-off-demo.json (texture.brand-ground with lit cells, brand.sign-off)
//   media          examples/media-demo.json (media.image, media.ken-burns and media.video: cover and contain, zoom, fade, the last frame held and the loop)
//   media-lottie   examples/media-lottie-demo.json  (Lottie in a box: hold, loop, speed, matte, mask, glyph text)
//   kinetic-text   examples/kinetic-text-demo.json (word rotate, word stack, char scramble, letter scatter, marker highlight)
//   caption-brand  examples/caption-brand-demo.json (text.caption v2: phase pills and phrase; diagram.line-draw v2 with outline)
//   transitions    examples/transitions-demo.json (every transition kind; video, Lottie and the same template on both sides)
//   scene-title    examples/scene-title-demo.json (title on four surfaces of one brand)
//   reveal         examples/reveal-demo.json (layer revealed by a circle and by a 45° band; pulse on a layer)
//   frames         examples/frames-demo.json (window, browser and split screen around other layers)
//   metrics        examples/metrics-demo.json (counter, bars, cards, ring and timeline; illustrative series)
//   caption-window examples/caption-window-demo.json (text.caption v2 in a window, on two surfaces)
//   acronym        examples/acronym-demo.json (acronym that opens into its words)
//   title-pop      examples/title-pop-demo.json (line that pops with the spring, in a balloon and bare)
//   repair-bench   examples/repair-bench-demo.json (the repair bench in perspective, with a synthetic narration)
//   support-desk-person-ad examples/support-desk-person-ad-demo.json (the same desk in an ad: title and caption lined up in the free area)
//   repair-bench-person examples/repair-bench-person-demo.json (a client on the bench: its place, shadow and hand)
//   surface-ink    examples/surface-ink-demo.json on every surface of the brand (the versions that follow the ink of the ground)
//   data-sound-surface examples/data-sound-surface-demo.json (data-sound.* v3 on a light ground)
//   repair-bench-ad examples/repair-bench-ad-demo.json (scene.repair-bench v3 in an ad: the camera farther, nothing under the caption)
//   light-studio   examples/light-studio-demo.json (the light studio in perspective, with a synthetic narration)
//   light-studio-person  examples/light-studio-person-demo.json (the same studio with a character who takes the note)
//   meeting-table  examples/meeting-table-demo.json (the meeting table in perspective, with a synthetic narration)
//   meeting-table-person  examples/meeting-table-person-demo.json (the same table with a client in front of it)
//   particles      examples/particles-demo.json (dust from a point, cleared)
//   support-desk   examples/support-desk-demo.json (the support desk in perspective, with a synthetic narration)
//   network-room   examples/network-room-demo.json (the server room in perspective, with a synthetic narration)
//   network-room-person examples/network-room-person-demo.json (a client in the server room: its place, shadow and hand)
//   support-desk-person examples/support-desk-person-demo.json (a client on the support desk: its place, shadow and hand)
//   clients        examples/clients-demo.json (character.client on both sides, one state per frame)
//   reception-counter   examples/reception-counter-demo.json (the reception in perspective, with a synthetic narration)
//   reception-counter-person examples/reception-counter-person-demo.json (a client behind the counter: its place and the hand on the bell)
//   caption-blocks examples/caption-blocks-demo.json (text.caption v5: blocks of the author, highlight in the brand color)
//   caption-ground examples/caption-ground-demo.json (text.caption v7 and the templates that follow it: over a light picture, band, its own words)
//   brand-color    examples/brand-color-demo.json (title band, badge, CTA, spec table and mascot v2: no yellow by default)
//   surfaces-<brand> examples/surface-demo.json (the same title on every surface of each kit: a new surface is in at once)
//   team-room, support-room, server-room, lab-room, reception-room  examples/<suite>-demo.json (the closed rooms, one frame
//                  or more for each shot; the way in is in the first two)
//   support-desk-ad examples/support-desk-ad-demo.json (scene.support-desk v4 in an ad: label across the drive, all in the free area)
//   light-studio-v3 examples/light-studio-person-demo.json with the scene in v3 (the pad of notes inside the strict margin)
//   <suite>-v2, tech-stage-v3  the same documents in the version whose caption follows text.caption v5 (few frames)
//   english-speech examples/english-speech-demo.json (character.client v3: one opening of the mouth in «fine» or «note»)
//   server-room-v3 examples/server-room-demo.json with the scene in v3 (the racks begin below the title in the shot detail)
//   move           examples/move-demo.json (three layers that move, one of them on the words of the narration)
//   live           examples/live-demo.json (an icon that bounces and squashes, a badge with elastic, a repeated arrow and a sign that sways and wobbles)
//   path, path-wide  examples/path-demo.json and path-wide-demo.json (a layer that turns along a curve, a queue around a closed line; lying down, a queue in frames and one that flips)
//   route, route-wide  examples/route-demo.json and route-wide-demo.json (three cities with a stop; lying down, a turned map and an arc over a map.reveal)
//   group, group-wide  examples/group-demo.json and group-wide-demo.json (a card of four layers moved as one, with a badge that
//                  comes in inside it; lying down, two cards that change places)
//   link, link-wide  examples/link-demo.json and link-wide-demo.json (an arrow that follows a turned group and the bar of the
//                  scene; lying down, gears, an arrow after a walker and the bar of the video over a cut)
//   pattern, pattern-wide  examples/pattern-demo.json and pattern-wide-demo.json (a grid that arrives from its middle, scattered
//                  gears each at its own point of a cycle; lying down, a wave in a line, arrows along a path, a circle)
//   template-layers examples/template-layers-demo.json (layers over a template: source note, picture; curiosity.scene and story.* v4)
//   text-fit       examples/text-fit-demo.json (the versions of the text elements that keep inside the margins)
//   media-cutout   examples/media-cutout-demo.json (a cut-out picture with nothing behind it; the camera that slides at zoom 1)
//   pieces-by-hand examples/pieces-by-hand-demo.json (basic.block, diagram.curved-arrow and data.timeline-scroll v2)
//   tree-by-words  examples/tree-by-words-demo.json (diagram.tree v2, one word of the narration for each node)
//   data-close     examples/data-close-demo.json (line-chart v3 without the grid, sprite-swarm v2, the neutral baby)
//   data-sound-v4  examples/data-sound-demo.json as data-sound.sequence v4; data-sound-compare: data-sound.metric v4
//   rooms-by-frame examples/rooms-by-frame-demo.json (the rooms without narration, the shots by frame)
// scaffold:suite-docs (`npm run new` adds one line per new suite above this marker; keep it)
// The F5 examples use the PLACEHOLDER B-roll of examples/assets (images committed; the video is built with FFmpeg
// into the temp folder and extracted to frames by animation/render/lib/video-frames.mjs, as the renderer does).
// The F4 examples are narrated by the shared test transcript of
// animation/fixtures (context/default.context.json), so their captions follow
// real word frames without the API.
//
// Renders frames of the suite's document in chrome-headless-shell
// (software mode, the renderer's own flag list) through a test page that
// mirrors the runtime (tests/golden/page-entry.tsx), and:
//   1. checks determinism: every frame is rendered twice, in opposite seek
//      orders, and both captures must have the same SHA-256;
//   2. checks the decode order: every frame again in two fresh browser
//      contexts, once with its new images drawn by live frames before
//      decode() and once with them decoded before anything draws them; both
//      must match step 1 (a JPEG drawn below half its size used to depend on
//      that race, flow-handoff 800/834, 15/12/2026; page-entry.tsx);
//   3. compares the hashes with tests/golden/data-sound.hashes.json when that
//      file was recorded in the same environment (browser version, mode,
//      platform). Pixels legitimately differ across GPUs/drivers, so another
//      environment only gets the determinism check.
//
// Usage (inside animation/):
//   node tests/golden/run.ts                 check (skips when the browser is not installed)
//   node tests/golden/run.ts --update        record the hashes of this environment, with a sheet of the frames in
//                                            artifacts/golden/<suite>.png: what is on screen becomes the right answer, so look first
//   node tests/golden/run.ts --out <dir>     also write frame-<n>.png for visual review
//   node tests/golden/run.ts --frames 0,60   other frames (with --out; not compared)
//   node tests/golden/run.ts --doc <file>    another document (with --out; not compared)
//   node tests/golden/run.ts --suite <a,b>   only these suites (needed with --update, --out, --frames, --doc); --update
//                                            records them and no other; --out gets a folder for each when they are
//                                            several; --frames and --doc take one suite
//   node tests/golden/run.ts --jobs <n>      n suites at a time, each with its own browser and work folder (default 1);
//                                            scripts/run_tests.py asks for as many as the free memory takes
//
// Without --suite the run only passes when every suite of SUITES ended once and every *.hashes.json of this folder
// belongs to one of them: hashes nobody compares would look covered. A suite that throws fails by name and the others
// go on.
//
// The browser draws by software, so a frame does not depend on who else uses the GPU: no heavy-measure lock is taken
// here, and this never waits for a measurement nor makes one wait.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { platform, tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { generateManifestText } from '../../scripts/build-manifest.ts';
import { writeSheet } from '../../scripts/lib/sheet.ts';
import { brands } from '../../src/brand/index.ts';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import { validateDocument } from '../../src/validate/document.ts';
import { buildExampleVideo, exampleAssets, exampleImagePath } from '../helpers/example-assets.ts';
import { exampleContext } from '../helpers/example-context.ts';
import { packageRoot, repoRoot } from '../helpers/fixtures.ts';
import { parseGoldenRequest } from './request.ts';

interface Suite {
  frames: number[];
  hashes: string;
  doc: string;
  /**
   * Renders the document with every template scene moved to this version (F6): a version kept for saved
   * revisions stays covered by its old hashes without a second copy of the example.
   */
  templateVersion?: number;
  /** Moves one element of the document to a version, as `templateVersion` does for templates. */
  elementVersion?: { id: string; version: number };
  /** The one scene of the document again for each surface of the kit, in the order of the kit. */
  surfaces?: boolean;
  /** Renders the document in another kit: the gestures share one example and each brand has its hashes. */
  brand?: string;
}

// Frames: hook (0), entrances, keyword moments and the first/last frame of each scene.
const SUITES: Record<string, Suite> = {
  'data-sound': { frames: [0, 60, 119, 120, 180, 239, 300, 420, 719], hashes: 'data-sound.hashes.json', doc: 'data-sound-demo.json' },
  'data-sound-v1': { frames: [0, 60, 119, 120, 180, 239, 300, 420, 719], hashes: 'data-sound-v1.hashes.json', doc: 'data-sound-demo.json', templateVersion: 1 },
  'tech-stage': { frames: [0, 12, 30, 44, 60, 80, 100, 130, 160, 191, 215, 240, 260], hashes: 'tech-stage.hashes.json', doc: 'tech-stage-demo.json' },
  'caption-modes': { frames: [0, 10, 30, 50, 66, 75, 110, 130, 165, 185, 200, 226, 240, 255], hashes: 'caption-modes.hashes.json', doc: 'caption-modes-demo.json' },
  'keyword-pill': { frames: [0, 6, 20, 60, 75, 90, 100, 105, 130, 150, 191, 192, 215, 249, 250, 279], hashes: 'keyword-pill.hashes.json', doc: 'keyword-pill-demo.json' },
  curiosity: { frames: [0, 14, 30, 60, 100, 101, 112, 140, 191, 192, 230, 249, 250, 262, 280, 309], hashes: 'curiosity.hashes.json', doc: 'curiosity-demo.json' },
  story: { frames: [0, 30, 59, 66, 100, 149, 150, 170, 239, 240, 300, 329, 330, 360, 380, 449, 450, 500, 569, 570, 600, 689, 690, 720, 809], hashes: 'story.hashes.json', doc: 'narrative-demo.json' },
  'maps-compare': { frames: [0, 8, 20, 50, 95, 119, 120, 140, 200, 239, 240, 260, 300, 359, 360, 380, 404, 405, 420, 449], hashes: 'maps-compare.hashes.json', doc: 'maps-compare-demo.json' },
  'maps-timeline': { frames: [0, 30, 60, 66, 72, 119, 180, 300, 360, 420, 479, 480, 520, 560, 599], hashes: 'maps-timeline.hashes.json', doc: 'maps-timeline-demo.json' },
  'dev-board': { frames: [0, 20, 40, 62, 90, 125, 160, 200, 240, 300, 330, 360, 430, 470, 520, 590, 640, 700, 780, 830, 860, 880, 900, 925, 940, 999], hashes: 'dev-board.hashes.json', doc: 'dev-board-demo.json' },
  'flow-handoff': { frames: [0, 40, 74, 75, 110, 194, 195, 240, 284, 285, 320, 374, 375, 420, 474, 475, 530, 574, 575, 620, 664, 665, 720, 774, 775, 800, 834], hashes: 'flow-handoff.hashes.json', doc: 'flow-handoff-demo.json' },
  'text-formula-block': { frames: [0, 6, 13, 30, 58, 64, 99, 100, 112, 133, 150, 165, 199], hashes: 'text-formula-block.hashes.json', doc: 'text-formula-block-demo.json' },
  ...Object.fromEntries(brands.map((brand) => [`gesture-${brand.id}`, { frames: [0, 2, 5, 9, 14, 24, 60, 66, 71, 74], hashes: `gesture-${brand.id}.hashes.json`, doc: 'gesture-demo.json', brand: brand.id }])),
  'sign-off': { frames: [0, 10, 24, 29, 30, 36, 38, 40, 44, 60, 89], hashes: 'sign-off.hashes.json', doc: 'sign-off-demo.json' },
  'media': { frames: [0, 15, 29, 30, 34, 59, 60, 74, 89], hashes: 'media.hashes.json', doc: 'media-demo.json' },
  'media-lottie': { frames: [0, 6, 14, 19, 23, 27, 32, 50, 74, 75, 83, 90, 119, 120, 149, 150, 157, 165, 180, 209], hashes: 'media-lottie.hashes.json', doc: 'media-lottie-demo.json' },
  'kinetic-text': { frames: [0, 29, 30, 32, 35, 90, 94, 119, 120, 124, 132, 150, 176, 179, 180, 184, 190, 200, 254, 255, 262, 275, 314, 315, 328, 334, 345, 374], hashes: 'kinetic-text.hashes.json', doc: 'kinetic-text-demo.json' },
  'caption-brand': { frames: [0, 3, 20, 44, 45, 60, 80, 100, 101, 120, 150, 200, 249, 250, 258, 266, 274, 294], hashes: 'caption-brand.hashes.json', doc: 'caption-brand-demo.json' },
  transitions: { frames: [0, 100, 101, 106, 110, 111, 191, 197, 202, 249, 256, 262, 309, 317, 324, 399, 407, 414, 489, 497, 504, 534], hashes: 'transitions.hashes.json', doc: 'transitions-demo.json' },
  'scene-title': { frames: [0, 59, 60, 78, 100, 125, 190], hashes: 'scene-title.hashes.json', doc: 'scene-title-demo.json' },
  'reveal': { frames: [0, 29, 30, 33, 38, 45, 46, 104, 105, 112, 124, 150, 168, 170, 173, 178, 209], hashes: 'reveal.hashes.json', doc: 'reveal-demo.json' },
  'frames': { frames: [0, 4, 9, 40, 84, 89, 90, 120, 150, 165, 180, 200, 230, 239], hashes: 'frames.hashes.json', doc: 'frames-demo.json' },
  'metrics': { frames: [0, 8, 23, 24, 59, 60, 70, 90, 134, 135, 140, 150, 209, 210, 222, 230, 260, 300, 359, 360, 400, 404, 410, 460, 549], hashes: 'metrics.hashes.json', doc: 'metrics-demo.json' },
  'caption-window': { frames: [0, 3, 20, 44, 60, 100, 101, 120, 150, 200, 249], hashes: 'caption-window.hashes.json', doc: 'caption-window-demo.json' },
  'acronym': { frames: [0, 29, 32, 38, 50, 52, 60, 80, 109], hashes: 'acronym.hashes.json', doc: 'acronym-demo.json' },
  'title-pop': { frames: [0, 4, 5, 8, 12, 30, 50, 52, 56, 80], hashes: 'title-pop.hashes.json', doc: 'title-pop-demo.json' },
  'repair-bench': { frames: [0, 4, 9, 25, 28, 61, 64, 68, 104, 108, 113, 118, 146, 157, 199, 215, 230, 246, 254], hashes: 'repair-bench.hashes.json', doc: 'repair-bench-demo.json' },
  'support-desk-person-ad': { frames: [0, 20, 112, 150, 205, 261], hashes: 'support-desk-person-ad.hashes.json', doc: 'support-desk-person-ad-demo.json' },
  'repair-bench-person': { frames: [0, 25, 34, 48, 62, 110, 159, 168, 180, 205, 240, 254], hashes: 'repair-bench-person.hashes.json', doc: 'repair-bench-person-demo.json' },
  'surface-ink': { frames: [55, 115, 175, 235], hashes: 'surface-ink.hashes.json', doc: 'surface-ink-demo.json', surfaces: true },
  'data-sound-surface': { frames: [0, 35, 59], hashes: 'data-sound-surface.hashes.json', doc: 'data-sound-surface-demo.json' },
  'repair-bench-ad': { frames: [0, 60, 96, 112, 180, 254], hashes: 'repair-bench-ad.hashes.json', doc: 'repair-bench-ad-demo.json' },
  'light-studio': { frames: [0, 20, 36, 48, 60, 70, 79, 83, 88, 100, 108, 111, 120, 146, 149, 155, 172, 206, 226, 230, 260], hashes: 'light-studio.hashes.json', doc: 'light-studio-demo.json' },
  'light-studio-person': { frames: [0, 20, 58, 84, 112, 152, 176, 205, 216, 227, 233, 255], hashes: 'light-studio-person.hashes.json', doc: 'light-studio-person-demo.json' },
  'meeting-table': { frames: [0, 5, 9, 26, 34, 48, 58, 76, 82, 106, 118, 123, 150, 156, 160, 172, 204, 212, 221, 263], hashes: 'meeting-table.hashes.json', doc: 'meeting-table-demo.json' },
  'meeting-table-person': { frames: [0, 20, 45, 80, 98, 132, 170, 212, 250], hashes: 'meeting-table-person.hashes.json', doc: 'meeting-table-person-demo.json' },
  'particles': { frames: [0, 20, 54, 56, 60, 66, 67, 89], hashes: 'particles.hashes.json', doc: 'particles-demo.json' },
  'support-desk': { frames: [0, 6, 12, 58, 62, 107, 112, 124, 126, 147, 168, 169, 200, 261], hashes: 'support-desk.hashes.json', doc: 'support-desk-demo.json' },
  'network-room': { frames: [0, 8, 24, 45, 66, 72, 109, 120, 143, 160, 175, 176, 226, 231, 266], hashes: 'network-room.hashes.json', doc: 'network-room-demo.json' },
  'network-room-person': { frames: [0, 20, 45, 90, 125, 150, 171, 176, 195, 208, 240, 266], hashes: 'network-room-person.hashes.json', doc: 'network-room-person-demo.json' },
  'support-desk-person': { frames: [0, 25, 62, 85, 108, 112, 140, 166, 185, 215, 261], hashes: 'support-desk-person.hashes.json', doc: 'support-desk-person-demo.json' },
  'clients': { frames: [0, 40, 86, 118], hashes: 'clients.hashes.json', doc: 'clients-demo.json' },
  'reception-counter': { frames: [0, 8, 30, 81, 100, 123, 140, 168, 176, 182, 190, 198, 219, 228, 240, 275], hashes: 'reception-counter.hashes.json', doc: 'reception-counter-demo.json' },
  'reception-counter-person': { frames: [0, 20, 60, 81, 100, 123, 165, 176, 188, 206, 226, 237, 275], hashes: 'reception-counter-person.hashes.json', doc: 'reception-counter-person-demo.json' },
  'caption-blocks': { frames: [5, 14, 25, 55, 65, 125, 145, 170], hashes: 'caption-blocks.hashes.json', doc: 'caption-blocks-demo.json' },
  'caption-ground': { frames: [14, 30, 55, 80, 125, 180, 215], hashes: 'caption-ground.hashes.json', doc: 'caption-ground-demo.json' },
  'brand-color': { frames: [0, 12, 25, 80], hashes: 'brand-color.hashes.json', doc: 'brand-color-demo.json' },
  'curiosity-v2': { frames: [14, 60, 150, 240, 300], hashes: 'curiosity-v2.hashes.json', doc: 'curiosity-demo.json', templateVersion: 2 },
  'keyword-pill-v2': { frames: [14, 150, 230], hashes: 'keyword-pill-v2.hashes.json', doc: 'keyword-pill-demo.json', templateVersion: 2 },
  'story-v2': { frames: [100, 600], hashes: 'story-v2.hashes.json', doc: 'narrative-demo.json', templateVersion: 2 },
  'tech-stage-v3': { frames: [44, 130, 191, 260], hashes: 'tech-stage-v3.hashes.json', doc: 'tech-stage-demo.json', templateVersion: 3 },
  'dev-board-v2': { frames: [40, 160], hashes: 'dev-board-v2.hashes.json', doc: 'dev-board-demo.json', templateVersion: 2 },
  ...Object.fromEntries(brands.map((brand) => [`surfaces-${brand.id}`, { frames: Object.keys(brand.surfaces).map((_, i) => i * 40 + 35), hashes: `surfaces-${brand.id}.hashes.json`, doc: 'surface-demo.json', brand: brand.id, surfaces: true }])),
  'team-room': { frames: [0, 40, 80, 130, 190, 250, 340], hashes: 'team-room.hashes.json', doc: 'team-room-demo.json' },
  'support-room': { frames: [0, 40, 80, 130, 190, 270, 360], hashes: 'support-room.hashes.json', doc: 'support-room-demo.json' },
  'server-room': { frames: [0, 40, 80, 130, 190, 270, 370], hashes: 'server-room.hashes.json', doc: 'server-room-demo.json' },
  'lab-room': { frames: [0, 40, 80, 130, 190, 270, 390], hashes: 'lab-room.hashes.json', doc: 'lab-room-demo.json' },
  'reception-room': { frames: [0, 40, 80, 130, 190, 270, 370], hashes: 'reception-room.hashes.json', doc: 'reception-room-demo.json' },
  'support-desk-ad': { frames: [0, 20, 112, 150, 261], hashes: 'support-desk-ad.hashes.json', doc: 'support-desk-ad-demo.json' },
  'light-studio-v3': { frames: [112, 205, 216, 227], hashes: 'light-studio-v3.hashes.json', doc: 'light-studio-person-demo.json', elementVersion: { id: 'scene.light-studio', version: 3 } },
  'english-speech': { frames: [34, 38, 110, 150], hashes: 'english-speech.hashes.json', doc: 'english-speech-demo.json' },
  'server-room-v3': { frames: [212, 250, 300], hashes: 'server-room-v3.hashes.json', doc: 'server-room-demo.json', elementVersion: { id: 'scene.server-room', version: 3 } },
  'move': { frames: [5, 13, 46, 89], hashes: 'move.hashes.json', doc: 'move-demo.json' },
  'live': { frames: [15, 16, 28, 50, 89], hashes: 'live.hashes.json', doc: 'live-demo.json' },
  'path': { frames: [6, 30, 46, 70, 119], hashes: 'path.hashes.json', doc: 'path-demo.json' },
  'path-wide': { frames: [12, 45, 60, 88], hashes: 'path-wide.hashes.json', doc: 'path-wide-demo.json' },
  'route': { frames: [6, 30, 55, 84, 119], hashes: 'route.hashes.json', doc: 'route-demo.json' },
  'route-wide': { frames: [5, 40, 89, 120, 179], hashes: 'route-wide.hashes.json', doc: 'route-wide-demo.json' },
  'group': { frames: [10, 20, 40, 55, 105], hashes: 'group.hashes.json', doc: 'group-demo.json' },
  'group-wide': { frames: [8, 45, 61, 75, 119], hashes: 'group-wide.hashes.json', doc: 'group-wide-demo.json' },
  'link': { frames: [0, 13, 45, 90, 149], hashes: 'link.hashes.json', doc: 'link-demo.json' },
  'link-wide': { frames: [13, 50, 99, 105, 149], hashes: 'link-wide.hashes.json', doc: 'link-wide-demo.json' },
  'pattern': { frames: [4, 16, 40, 89, 100, 145], hashes: 'pattern.hashes.json', doc: 'pattern-demo.json' },
  'pattern-wide': { frames: [0, 25, 79, 92, 110, 169], hashes: 'pattern-wide.hashes.json', doc: 'pattern-wide-demo.json' },
  'horizontal-base': { frames: [0, 6, 14, 24, 42, 89, 90, 95, 149], hashes: 'horizontal-base.hashes.json', doc: 'horizontal-base-demo.json' },
  'horizontal-map': { frames: [60, 89, 179, 220, 226, 269, 270, 310, 369, 409, 449, 459, 499, 525, 549, 583, 609], hashes: 'horizontal-map.hashes.json', doc: 'horizontal-map-demo.json' },
  'horizontal-diagram': { frames: [40, 99, 209, 250, 299, 389, 440, 519, 560, 609, 610, 625, 680, 725, 789], hashes: 'horizontal-diagram.hashes.json', doc: 'horizontal-diagram-demo.json' },
  'horizontal-data': { frames: [8, 49, 58, 109, 135, 159, 215, 269, 300, 309, 340, 351, 353, 360, 391, 450, 466, 529, 543, 565, 597, 599, 635, 700, 758, 818], hashes: 'horizontal-data.hashes.json', doc: 'horizontal-data-demo.json' },
  'horizontal-text': { frames: [14, 40, 75, 98, 165, 190, 245, 303, 344, 372, 420, 445, 479, 520, 540, 614, 659, 668, 719, 749, 779, 809, 854], hashes: 'horizontal-text.hashes.json', doc: 'horizontal-text-demo.json' },
  'horizontal-ground': { frames: [20, 45, 75, 105, 135, 189, 190, 229, 245, 270, 300, 329, 345, 375, 408, 410, 411, 412, 420, 445, 475, 486, 515, 535, 575, 611], hashes: 'horizontal-ground.hashes.json', doc: 'horizontal-ground-demo.json' },
  'template-layers': { frames: [10, 60, 125, 200, 300, 380], hashes: 'template-layers.hashes.json', doc: 'template-layers-demo.json' },
  'text-fit': { frames: [6, 40, 55, 90, 140, 190, 240], hashes: 'text-fit.hashes.json', doc: 'text-fit-demo.json' },
  'media-cutout': { frames: [20, 42, 70, 98], hashes: 'media-cutout.hashes.json', doc: 'media-cutout-demo.json' },
  'pieces-by-hand': { frames: [4, 20, 60, 100, 135, 150, 200], hashes: 'pieces-by-hand.hashes.json', doc: 'pieces-by-hand-demo.json' },
  'tree-by-words': { frames: [60, 120, 200, 310, 350], hashes: 'tree-by-words.hashes.json', doc: 'tree-by-words-demo.json' },
  'data-close': { frames: [30, 58, 100, 140], hashes: 'data-close.hashes.json', doc: 'data-close-demo.json' },
  'data-sound-v4': { frames: [45, 95, 200], hashes: 'data-sound-v4.hashes.json', doc: 'data-sound-demo.json', templateVersion: 4 },
  'data-sound-compare': { frames: [30, 85, 175], hashes: 'data-sound-compare.hashes.json', doc: 'data-sound-compare-demo.json' },
  'rooms-by-frame': { frames: [40, 120, 190, 270], hashes: 'rooms-by-frame.hashes.json', doc: 'rooms-by-frame-demo.json' },
  // scaffold:suites (`npm run new` adds a suite above this marker; record it with `--suite <name> --update`)
};
/** The two sides of the raster/decode() race of the live page (DecodeOrder in page-entry.tsx). */
const DECODE_ORDERS = ['raster-first', 'decode-first'] as const;

const request = parseGoldenRequest(process.argv.slice(2), Object.keys(SUITES));

let installed: { executablePath: string; version: string } | null | undefined;
function browserInfo(): { executablePath: string; version: string } | null {
  if (installed === undefined) installed = askBrowser();
  return installed;
}

function askBrowser(): { executablePath: string; version: string } | null {
  try {
    const out = execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'install-browser.mjs'), '--check'], { encoding: 'utf8' });
    const info = JSON.parse(out.trim().split('\n').pop() ?? '{}');
    return info.status === 'present' ? { executablePath: info.executablePath, version: info.version } : null;
  } catch {
    return null;
  }
}

async function main(): Promise<number> {
  const { suites: only, jobs } = request;
  const names = only ?? Object.keys(SUITES);
  const waiting = [...names];
  const ended: string[] = [];
  const failed: string[] = [];
  const worker = async () => {
    for (let name = waiting.shift(); name !== undefined; name = waiting.shift()) {
      try {
        if ((await runSuite(name, SUITES[name])) !== 0) failed.push(name);
      } catch (error) {
        failed.push(name);
        console.error(`golden ${name}: FALHOU antes do fim`, error);
      }
      ended.push(name);
    }
  };
  await Promise.all(Array.from({ length: jobs }, worker));
  if (only?.length === 1) return failed.length > 0 ? 1 : 0;

  const golden = join(packageRoot, 'tests', 'golden');
  const compared = new Set(Object.values(SUITES).map(({ hashes }) => hashes));
  // Hashes without a suite are the business of the whole run: another agent may be adding one.
  const orphans = only ? [] : readdirSync(golden).filter((file) => file.endsWith('.hashes.json') && !compared.has(file));
  if (orphans.length > 0) console.log(`golden: FALHOU, nenhum conjunto confere ${orphans.join(', ')}`);
  const once = ended.length === names.length && names.every((name) => ended.includes(name));
  if (!once) console.log(`golden: FALHOU, a lista de conjuntos não rodou inteira uma vez (${ended.length} de ${names.length})`);
  console.log(`golden: ${ended.length} de ${names.length} conjuntos, ${jobs} por vez${failed.length > 0 ? `; FALHARAM: ${failed.join(', ')}` : ''}`);
  return failed.length > 0 || orphans.length > 0 || !once ? 1 : 0;
}

/**
 * Boot assets of the F5 examples: the committed placeholder images by file URL and, when the document uses it, the
 * placeholder video as frames pre-extracted with the renderer's own module (never a <video> in the page).
 */
async function goldenAssets(work: string, documentText: string, composition: unknown) {
  const assets: Record<string, { kind: string; url: string; frames?: { urlPattern: string; count: number; fps: number }; data?: unknown }> = {};
  for (const asset of exampleAssets()) {
    if (!documentText.includes(asset.assetId)) continue;
    if (asset.kind === 'image') {
      assets[asset.assetId] = { kind: 'image', url: pathToFileURL(exampleImagePath(asset)).href };
      continue;
    }
    if (asset.kind === 'lottie') {
      const path = exampleImagePath(asset);
      assets[asset.assetId] = { kind: 'lottie', url: pathToFileURL(path).href, data: JSON.parse(readFileSync(path, 'utf8')) };
      continue;
    }
    const video = buildExampleVideo(join(work, 'video-src'));
    if (!video) throw new Error('O exemplo usa o vídeo placeholder e o FFmpeg não gerou o arquivo (FFmpeg no PATH?).');
    const { withVideoFrames } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'video-frames.mjs')).href);
    const extracted = await withVideoFrames(
      // The composition decides which frame ranges are extracted (the range rule of video-frames.mjs).
      { profile: 'draft', composition, ffmpeg: { executablePath: 'ffmpeg' }, allowedRoots: [], assets: [{ assetId: asset.assetId, kind: 'video', path: video, sha256: '' }] },
      { dir: join(work, 'video-frames') },
    );
    assets[asset.assetId] = { kind: 'video', url: pathToFileURL(video).href, frames: extracted.assets[0].frames };
  }
  return assets;
}

function suiteDocument(source: string, suite: Suite): string {
  const text = suite.brand === undefined ? source : JSON.stringify({ ...JSON.parse(source), brand: suite.brand });
  if (suite.templateVersion === undefined && !suite.elementVersion && !suite.surfaces) return text;
  interface SuiteLayer { id: string; element: { id: string; version: number }; props: Record<string, unknown> }
  const doc = JSON.parse(text) as { brand: string; scenes: { id: string; name: string; kind: string; template?: { version: number }; layers?: SuiteLayer[] }[] };
  if (suite.surfaces) {
    const [scene] = doc.scenes;
    // Ids are unique in a document: the first digits of each say which surface it is.
    const own = (id: string, i: number) => `${i.toString(16).padStart(8, '0')}${id.slice(8)}`;
    doc.scenes = Object.keys(brands.find(({ id }) => id === doc.brand)!.surfaces).map((surface, i) => ({
      ...scene,
      id: own(scene.id, i),
      name: `Superfície ${surface}`,
      layers: scene.layers!.map((layer) => ({ ...layer, id: own(layer.id, i), props: 'surface' in layer.props ? { ...layer.props, surface } : layer.props })),
    }));
  }
  for (const scene of doc.scenes) {
    if (suite.templateVersion !== undefined && scene.kind === 'template' && scene.template) scene.template.version = suite.templateVersion;
    for (const layer of scene.layers ?? []) if (layer.element.id === suite.elementVersion?.id) layer.element.version = suite.elementVersion.version;
  }
  return JSON.stringify(doc);
}

/** The page and the manifest are the same for every suite: compiled once per run. */
let compiled: Promise<{ manifest: AnimationManifest; page: string }> | undefined;
const compile = () => (compiled ??= build({
  absWorkingDir: packageRoot,
  entryPoints: ['tests/golden/page-entry.tsx'],
  bundle: true,
  write: false,
  format: 'iife',
  platform: 'browser',
  jsx: 'automatic',
  define: { 'process.env.NODE_ENV': '"production"' },
  logLevel: 'silent',
}).then((bundle) => ({ manifest: JSON.parse(generateManifestText()) as AnimationManifest, page: bundle.outputFiles[0].text })));

async function runSuite(name: string, suite: Suite): Promise<number> {
  const HASHES_FILE = join(packageRoot, 'tests', 'golden', suite.hashes);
  const DEFAULT_DOC = join(packageRoot, 'examples', suite.doc);
  const GOLDEN_FRAMES = suite.frames;
  const browser = browserInfo();
  if (!browser) {
    console.log('golden: chrome-headless-shell ausente (scripts/setup-animation.ps1); teste pulado.');
    return 0;
  }
  const require = createRequire(join(packageRoot, 'render', 'package.json'));
  let puppeteer: any;
  try {
    puppeteer = require('puppeteer-core');
  } catch {
    console.log('golden: puppeteer-core ausente em animation/render (npm ci lá); teste pulado.');
    return 0;
  }
  const { chromiumArgs } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'flags.mjs')).href);

  const { manifest, page: pageScript } = await compile();
  const docPath = request.doc;
  const docText = suiteDocument(readFileSync(docPath ?? DEFAULT_DOC, 'utf8'), suite);
  const result = validateDocument(docText, exampleContext(manifest));
  if (!result.composition) throw new Error(`demo inválido: ${JSON.stringify(result.issues)}`);
  const composition = result.composition;
  const brand = manifest.brands.find((b) => b.id === composition.brand)!;

  const outDir = request.out !== undefined && request.suites!.length > 1 ? join(request.out, name) : request.out;
  // Custom frames or document: review renders only, never compared or recorded.
  const custom = request.frames !== undefined || docPath !== undefined;
  const frames = request.frames ?? GOLDEN_FRAMES;

  const work = mkdtempSync(join(tmpdir(), 'clipforge-golden-'));
  const boot = {
    composition: result.composition,
    assets: await goldenAssets(work, docText, result.composition),
    // Every brand font (display, body, hand, mono...), so templates that use `useFontFamily('hand')` render.
    fonts: brand.fonts.map((f) => ({ token: f.token, family: f.family, url: pathToFileURL(join(repoRoot, f.file)).href, weight: `${f.weight.min} ${f.weight.max}`, style: f.style })),
  };
  writeFileSync(join(work, 'page.js'), pageScript);
  writeFileSync(
    join(work, 'index.html'),
    `<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#000;overflow:hidden}#root{width:${composition.width}px;height:${composition.height}px}</style></head>` +
      `<body><div id="root"></div><script>window.__reviewBoot=${JSON.stringify(boot).replace(/</g, '\\u003c')};</script><script src="page.js"></script></body></html>`,
  );

  const environment = { browser: browser.version, mode: 'software', platform: platform() };
  const hashes: Record<number, string[]> = {};
  const decodeOrderHashes: Record<number, Record<string, string>> = {};
  let instance: any;
  let sheet: string | null = null;
  try {
    instance = await puppeteer.launch({
      executablePath: browser.executablePath,
      headless: 'shell',
      pipe: true,
      args: chromiumArgs({ gpuMode: 'software', beginFrame: false }),
      defaultViewport: { width: composition.width, height: composition.height, deviceScaleFactor: 1 },
    });
    // A scene that throws leaves the page blank, and a blank frame has a hash like any other.
    const failures: string[] = [];
    const openReviewPage = async (context: any) => {
      const reviewPage = await context.newPage();
      reviewPage.on('pageerror', (error: Error) => failures.push(error.message));
      await reviewPage.goto(pathToFileURL(join(work, 'index.html')).href);
      await reviewPage.evaluate(() => (window as any).__review.ready);
      return reviewPage;
    };
    const page = await openReviewPage(instance);
    const shoot = async (target: any, frame: number, order: string) => {
      await target.evaluate((f: number, o: string) => (window as any).__review.seek(f, o), frame, order);
      const png: Uint8Array = await target.screenshot({ type: 'png' });
      if (failures.length > 0) throw new Error(`golden ${name}, quadro ${frame}: a página falhou: ${failures[0]}`);
      return { png, hash: createHash('sha256').update(png).digest('hex') };
    };
    const capture = async (frame: number) => {
      const { png, hash } = await shoot(page, frame, 'normal');
      hashes[frame] ??= [];
      hashes[frame].push(hash);
      return png;
    };
    for (const frame of frames) {
      const png = await capture(frame);
      if (outDir) {
        mkdirSync(outDir, { recursive: true });
        writeFileSync(join(outDir, `frame-${frame}.png`), png);
      }
      if (request.update) writeFileSync(join(work, `sheet-${frame}.png`), png);
    }
    for (const frame of [...frames].reverse()) {
      const png = await capture(frame);
      // Diagnostic: keep the reverse-order capture of a frame that changed, to diff it.
      if (outDir && hashes[frame][0] !== hashes[frame][1]) writeFileSync(join(outDir, `frame-${frame}.reverse.png`), png);
    }
    // Decode order check: each side of the live page's raster/decode race, each in a fresh browser context (no image
    // decoded by the passes above, whose cached decodes would hide the difference). See DecodeOrder in page-entry.tsx.
    for (const order of DECODE_ORDERS) {
      const context = await instance.createBrowserContext();
      try {
        const orderPage = await openReviewPage(context);
        for (const frame of frames) {
          const { png, hash } = await shoot(orderPage, frame, order);
          decodeOrderHashes[frame] ??= {};
          decodeOrderHashes[frame][order] = hash;
          if (outDir && hash !== hashes[frame][0]) writeFileSync(join(outDir, `frame-${frame}.${order}.png`), png);
        }
      } finally {
        await context.close().catch(() => {});
      }
    }
    if (request.update) {
      const folder = join(repoRoot, 'artifacts', 'golden');
      mkdirSync(folder, { recursive: true });
      sheet = join(folder, `${name}.png`);
      const cells = frames.map((frame) => ({ label: `quadro ${frame}`, image: join(work, `sheet-${frame}.png`) }));
      await writeSheet(browser.executablePath, cells, sheet, { title: `golden ${name}`, frame: composition });
    }
  } finally {
    await instance?.close().catch(() => {});
    rmSync(work, { recursive: true, force: true });
  }

  let failures = 0;
  for (const frame of frames) {
    const [a, b] = hashes[frame];
    if (a !== b) {
      failures++;
      console.log(`golden ${name}: FALHA determinismo: quadro ${frame} mudou com a ordem dos seeks (${a.slice(0, 12)} ≠ ${b.slice(0, 12)})`);
    }
    for (const order of DECODE_ORDERS) {
      const other = decodeOrderHashes[frame]?.[order];
      if (other !== a) {
        failures++;
        console.log(`golden ${name}: FALHA decodificação: quadro ${frame} muda com a ordem raster/decode() das imagens (${order}: ${String(other).slice(0, 12)} ≠ ${a.slice(0, 12)})`);
      }
    }
  }
  const current = Object.fromEntries(frames.map((f) => [f, hashes[f][0]]));
  if (request.update) {
    writeFileSync(HASHES_FILE, JSON.stringify({ environment, frames: current }, null, 2) + '\n');
    console.log(`golden ${name}: ${frames.length} hashes gravados em tests/golden/${suite.hashes}\n  olhe a folha antes do commit: ${sheet}`);
  } else if (!custom && existsSync(HASHES_FILE)) {
    const stored = JSON.parse(readFileSync(HASHES_FILE, 'utf8')) as { environment: typeof environment; frames: Record<string, string> };
    if (JSON.stringify(stored.environment) !== JSON.stringify(environment)) {
      console.log(`golden ${name}: hashes gravados em outro ambiente (${JSON.stringify(stored.environment)}); só o determinismo foi conferido.`);
    } else {
      for (const frame of frames) {
        if (stored.frames[frame] !== current[frame]) {
          failures++;
          console.log(`golden ${name}: FALHA golden: quadro ${frame} ${current[frame].slice(0, 12)} ≠ gravado ${String(stored.frames[frame]).slice(0, 12)}`);
        }
      }
    }
  }
  console.log(failures === 0 ? `golden ${name}: ok (${frames.length} quadros, ${environment.mode})` : `golden ${name}: ${failures} falha(s)`);
  return failures === 0 ? 0 : 1;
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error) => {
    console.error(error);
    process.exitCode = 1;
  },
);
