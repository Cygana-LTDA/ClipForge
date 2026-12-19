/**
 * Fields common to the story.* scene structures (docs/index.html#animacao-catalogo,
 * "estruturas de cena"). Each structure is its own small template so
 * its required props are validated; they all share an optional B-roll, an
 * optional narration caption (off by default) and a background.
 */

import { BACKGROUND_FIELD, BROLL_FIELD, captionField, type BackdropProps, type TemplateCaption } from '../shared/fields.ts';

export const STORY_COMMON_FIELDS = {
  broll: BROLL_FIELD,
  caption: captionField(['punch', 'pill'], 'none'),
  background: BACKGROUND_FIELD,
} as const;

export interface StoryCommonProps extends BackdropProps {
  caption: TemplateCaption;
}
