/**
 * Templates whose scenes are sonified (audio.sonify, document v2). Any other
 * scene is silence. Shared by the validator (warning audio.sonify.no_data_scenes)
 * and the score; the C# twin is AnimationSonify.SonifiedTemplates.
 */

import type { EntryRef } from '../composition/types.ts';

export const SONIFIED_TEMPLATES: readonly EntryRef[] = [
  { id: 'data-sound.metric', version: 1 },
  { id: 'data-sound.sequence', version: 1 },
  // v2 (15/12/2026) only changes the default layout; the line and its score are the same.
  { id: 'data-sound.metric', version: 2 },
  { id: 'data-sound.sequence', version: 2 },
  // v3 only changes the colors.
  { id: 'data-sound.metric', version: 3 },
  { id: 'data-sound.sequence', version: 3 },
];

export function isSonifiedTemplate(ref: EntryRef): boolean {
  return SONIFIED_TEMPLATES.some((t) => t.id === ref.id && t.version === ref.version);
}
