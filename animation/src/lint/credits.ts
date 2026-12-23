/**
 * Credits a drawing asks for in the description of the piece (docs/index.html#animacao-lint). They are not on screen, so
 * nothing else reminds whoever delivers it.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { PENGUIN_CREDIT } from '../elements/character/client/manifest.ts';
import { LintCodes, type LintIssue } from './types.ts';

export function creditIssues(composition: ResolvedComposition): LintIssue[] {
  for (const [i, scene] of composition.scenes.entries()) {
    if (scene.kind !== 'layers') continue;
    for (const [j, layer] of scene.layers.entries()) {
      if (layer.element.id !== 'character.client' || layer.props.who !== 'penguin') continue;
      // Once for the piece, however many scenes it is in: the description has one credit.
      return [{
        severity: 'warning',
        code: LintCodes.creditRequired,
        path: `/scenes/${i}/layers/${j}/props/who`,
        frame: scene.startFrame + layer.startFrame,
        message: `Esta peça tem o pinguim do Linux: a descrição precisa do crédito «${PENGUIN_CREDIT}».`,
        expected: PENGUIN_CREDIT,
        hint: 'Aviso: copie o texto para a descrição de cada rede. O lint não lê a descrição, então o aviso continua depois disso.',
      }];
    }
  }
  return [];
}
