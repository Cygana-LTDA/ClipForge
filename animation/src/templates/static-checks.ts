/**
 * Static template checks (F5): warnings computed from the resolved composition
 * alone, before any render, for template rules that depend on how a template
 * DRAWS (its geometry), which the document validators cannot know.
 *
 * Why here and not in the validators: the C# and TypeScript validators must
 * return the same issues for every shared fixture and stay generic over the
 * manifest; a rule like "the pencil passes over a text" needs the stroke
 * geometry of the diagram elements, which exists only in this package.
 * Porting it to the Core would duplicate that geometry for a heuristic warning.
 * So these checks run where the package's code already runs:
 * - the renderer's `lint` profile adds them to `lint.json` (render/lib/lint.mjs),
 *   which the API validates (AnimationLint.Codes) and returns on
 *   POST …/lint and in the delivery gate (warnings never block);
 * - the Studio runs them on the composition the Player shows.
 *
 * Every issue is a warning with the same shape as a layout lint issue
 * (`frame` = absolute composition frame).
 */

import type { ResolvedComposition } from '../composition/types.ts';
import type { LintIssue } from '../lint/types.ts';
import type { DevBoardProps } from './dev-board/manifest.ts';
import { PEN_OVER_TEXT, penOverText } from './dev-board/pen-check.ts';

export { PEN_OVER_TEXT } from './dev-board/pen-check.ts';

/** Codes of the static template checks (all warnings). */
export const TEMPLATE_CHECK_CODES = [PEN_OVER_TEXT] as const;

export function templateStaticIssues(composition: ResolvedComposition): LintIssue[] {
  const issues: LintIssue[] = [];
  composition.scenes.forEach((scene, i) => {
    if (scene.kind !== 'template') return;
    if (scene.template.id === 'dev-board.scene') {
      const props = scene.props as unknown as DevBoardProps;
      for (const hit of penOverText(props, composition.words ?? [], scene.startFrame, scene.durationFrames, scene.template.version >= 3 ? 2 : 1)) {
        const pen = props.steps![hit.penStep];
        const text = props.steps![hit.textStep];
        issues.push({
          severity: 'warning',
          code: PEN_OVER_TEXT,
          path: `/scenes/${i}/props/steps/${hit.penStep}`,
          message: `O lápis do passo ${hit.penStep} ("${pen.kind}") passa sobre o texto do passo ${hit.textStep} ("${text.kind}") a partir do quadro ${hit.sceneFrame} da cena.`,
          frame: scene.startFrame + hit.sceneFrame,
          hint: 'Um lápis sobre texto derruba o contraste (o lint de layout pode bloquear a entrega com lint.contrast.low). Afaste os passos, mude quando o traço é desenhado ou desligue pen.',
        });
      }
    }
  });
  return issues;
}
