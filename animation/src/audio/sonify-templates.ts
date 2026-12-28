/**
 * Templates whose scenes are sonified (audio.sonify, document v2). Any other
 * scene is silence. Shared by the validator (warning audio.sonify.no_data_scenes)
 * and the score; the C# twin is AnimationSonify.SonifiedTemplates.
 */

import type { EntryRef } from '../composition/types.ts';

// v2 (15/12/2026) only changes the default layout, v3 only the colors and v4 only the zones and the title: the line and its score are the same.
export const SONIFIED_TEMPLATES: readonly EntryRef[] = [1, 2, 3, 4].flatMap((version) => [{ id: 'data-sound.metric', version }, { id: 'data-sound.sequence', version }]);

export function isSonifiedTemplate(ref: EntryRef): boolean {
  return SONIFIED_TEMPLATES.some((t) => t.id === ref.id && t.version === ref.version);
}
