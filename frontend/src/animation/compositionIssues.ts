import { templateStaticIssues, transitionIssues } from '@clipforge/animation'
import type { ResolvedComposition, ValidationIssue } from '@clipforge/animation'

/**
 * Static checks of the composition the Player shows, before any render: template rules (pencil over text in the dev
 * board, F5) and what a scene transition hides. The API's lint (renderer `lint` profile) reports the same issues.
 */
export function compositionIssues(composition: ResolvedComposition): ValidationIssue[] {
  return [...templateStaticIssues(composition), ...transitionIssues(composition)]
    .map(({ severity, code, path, message, hint }) => ({ severity, code, path, message, hint }))
}
