// One small picture per template and element of the catalogue, for the library (docs/index.html#biblioteca).
//
//   npm run preview -- --list                                  {item, stamp, why?} of every entry, one JSON per line
//   npm run preview -- --out <pasta> [--item <id>@<versão>]    draws them and says each file, one JSON per line
//
// Each entry is drawn inside a scene of examples/ that uses it, without the other layers, at the moment it covers more
// of the frame; what is small is cut close. An entry no example uses has no picture: put it in examples/parts-demo.json.
// The stamp changes with the entry, the code that draws it or its scene. Drawn on the CPU, with no turn in the queue.
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { ExampleError, runTool } from './lib/example-error.ts';
import { prepareExample, type PreparedExample } from './lib/example-input.ts';
import { drawPictures, type Shot } from './lib/preview-draw.ts';
import { atVersion, exampleFile, previewItems, type PreviewItem } from './lib/preview-plan.ts';

const NO_EXAMPLE = 'nenhum exemplo de animation/examples usa este item';
const say = (line: Record<string, unknown>) => console.log(JSON.stringify(line));

/** Moments looked at, as parts of the time on screen: a build-up is complete late, and an exit has not begun. */
const MOMENTS = [0.45, 0.65, 0.85];

function shotOf({ key, place }: PreviewItem, { composition }: PreparedExample): Shot {
  const scene = composition.scenes[place!.scene];
  const layer = place!.layer === undefined || !('layers' in scene) || !scene.layers ? undefined : scene.layers[place!.layer];
  const [from, to] = layer ? [layer.startFrame, Math.min(layer.endFrame, scene.durationFrames)] : [0, scene.durationFrames];
  return { key, scene: scene.id, layer: layer?.id, frames: MOMENTS.map((part) => scene.startFrame + from + Math.floor((to - from - 1) * part)) };
}

runTool(async () => {
  const { values } = parseArgs({ options: { list: { type: 'boolean' }, out: { type: 'string' }, item: { type: 'string', multiple: true } } });
  if (!values.list && !values.out) throw new ExampleError('uso: npm run preview -- --list | --out <pasta> [--item <id>@<versão> …]');
  const all = await previewItems();
  if (values.list) {
    for (const { key, stamp, place } of all) say({ item: key, stamp, ...(place ? {} : { why: NO_EXAMPLE }) });
    return 0;
  }
  const unknown = (values.item ?? []).filter((key) => !all.some((item) => item.key === key));
  if (unknown.length > 0) throw new ExampleError(`fora do catálogo: ${unknown.join(', ')}`);
  const out = resolve(values.out!);
  mkdirSync(out, { recursive: true });

  // Items that use the same example in the version it has are drawn in one opening of the browser.
  const groups = new Map<string, PreviewItem[]>();
  for (const item of all.filter(({ key }) => !values.item || values.item.includes(key))) {
    if (!item.place) say({ item: item.key, why: NO_EXAMPLE });
    else {
      const own = item.place.version === item.entry.version ? item.place.file : `${item.place.file} ${item.key}`;
      groups.set(own, [...(groups.get(own) ?? []), item]);
    }
  }
  for (const items of groups.values()) {
    const { place, entry } = items[0];
    let prepared: PreparedExample | undefined;
    try {
      prepared = prepareExample(exampleFile(place!.file), { software: true, ...(place!.version === entry.version ? {} : { edit: (document) => atVersion(document, place!, entry.version) }) });
      for await (const { key, picture, why } of drawPictures(prepared, items.map((item) => shotOf(item, prepared!)))) {
        if (!picture) say({ item: key, why });
        else {
          const file = join(out, `${key}.jpg`);
          writeFileSync(file, picture);
          say({ item: key, file });
        }
      }
    } catch (error) {
      // One example that does not draw must not stop the others; the reason goes with each of its items.
      for (const { key } of items) say({ item: key, why: `${place!.file} não desenhou: ${(error as Error).message.split('\n').slice(0, 3).join(' ').slice(0, 300)}` });
    } finally {
      // Windows keeps a file of the closed browser busy for a moment. A leftover in the temp folder is not worth the
      // pictures that would not be made.
      try {
        if (prepared) rmSync(prepared.scratch, { recursive: true, force: true, maxRetries: 8, retryDelay: 250 });
      } catch (error) {
        console.error(`sobrou uma pasta temporária: ${(error as Error).message}`);
      }
    }
  }
  return 0;
});
