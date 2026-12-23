/**
 * Which prop moves a text sideways. The mark of a text names one place prop, almost always its `y`; for what goes over
 * a side margin the fix is another one: the `x` next to it, the width, or the text itself, by what the element has.
 */
import { elementEntries, templateEntries } from '../catalog/entries.ts';
import type { ResolvedComposition } from '../composition/types.ts';
import type { PropSchema } from '../manifest/types.ts';
import type { MeasuredText } from './types.ts';

const VERTICAL = /^(y|top)$/;
const SIDEWAYS = ['x', 'left', 'width', 'maxWidth'];

type Fields = Record<string, PropSchema>;

export function horizontalPlace(composition: ResolvedComposition) {
  return ({ scene: i, layer: j, prop, place }: Pick<MeasuredText, 'scene' | 'layer' | 'prop' | 'place'>): string | null => {
    if (place === null) return null;
    const segments = place.split('/').slice(1);
    const name = segments.pop() ?? '';
    // `/x`, `/layout`, `/labelX`: the mark already says it.
    if (!VERTICAL.test(name)) return place;
    const scene = composition.scenes[i];
    const ref = scene?.kind === 'template' ? scene.template : j === null ? undefined : scene?.layers[j]?.element;
    const entries = scene?.kind === 'template' ? templateEntries : elementEntries;
    let fields: Fields | undefined = ref && (entries.find((entry) => entry.id === ref.id && entry.version === ref.version)?.props as Fields | undefined);
    for (const segment of segments) {
      const schema: PropSchema | undefined = fields?.[segment];
      fields = schema?.type === 'object' ? (schema.fields as Fields) : undefined;
    }
    const sideways = SIDEWAYS.find((candidate) => fields && candidate in fields);
    if (sideways) return ['', ...segments, sideways].join('/');
    // No prop moves it sideways: a shorter text is the only fix.
    return fields ? (prop ?? place) : place;
  };
}
