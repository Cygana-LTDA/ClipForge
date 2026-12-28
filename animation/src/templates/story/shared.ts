/**
 * Fields common to the story.* scene structures (docs/index.html#animacao-catalogo,
 * "estruturas de cena"). Each structure is its own small template so
 * its required props are validated; they all share an optional B-roll, an
 * optional narration caption (off by default) and a background.
 */

import { BACKGROUND_FIELD, BROLL_FIELD, captionField, captionFieldV5, captionFieldV7, type BackdropProps, type TemplateCaption } from '../shared/fields.ts';

export const STORY_COMMON_FIELDS = {
  broll: BROLL_FIELD,
  caption: captionField(['punch', 'pill'], 'none'),
  background: BACKGROUND_FIELD,
} as const;

/** Of the versions whose caption follows `text.caption` v5. */
export const STORY_COMMON_FIELDS_V2 = { ...STORY_COMMON_FIELDS, caption: captionFieldV5(['punch', 'pill'], 'none') } as const;

/** Of the versions whose caption follows `text.caption` v7. */
export const STORY_COMMON_FIELDS_V3 = { ...STORY_COMMON_FIELDS, caption: captionFieldV7(['punch', 'pill'], 'none') } as const;

export interface StoryCommonProps extends BackdropProps {
  caption: TemplateCaption;
}
