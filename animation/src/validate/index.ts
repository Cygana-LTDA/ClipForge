// Document and manifest validators (pure: no DOM, no filesystem, no network).
// The Studio uses these to validate a document before sending it to the API;
// the API runs the C# validator with the same rules and fixtures.
export { validateDocument, MAX_DOCUMENT_BYTES } from './document.ts';
export type {
  NarrationSnapshot,
  TranscriptSnapshot,
  TranscriptWordSnapshot,
  ValidationContext,
  ValidationResult,
} from './document.ts';
export type { Severity, ValidationIssue } from './issues.ts';
export { parseRichText } from './props.ts';
export { validateManifest, validateManifestText } from '../manifest/validate-manifest.ts';
export type { ManifestValidationResult } from '../manifest/validate-manifest.ts';
export { entryForFormat } from '../manifest/entry-formats.ts';
