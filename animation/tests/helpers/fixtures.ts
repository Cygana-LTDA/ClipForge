// Harness for animation/fixtures/ (see fixtures/README.md, "Como o harness roda
// uma fixture"). Fixtures are read-only: they are shared with the C# validator.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { ValidationContext } from '../../src/validate/document.ts';
import type { AnimationManifest } from '../../src/manifest/types.ts';

export const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
export const fixturesRoot = join(packageRoot, 'fixtures');
export const repoRoot = resolve(packageRoot, '..');

export interface ExpectedIssue {
  severity: 'error' | 'warning';
  code: string;
  path: string;
  /** Compared when present: the fixtures of withdrawn entries. */
  message?: string;
}

export interface ExpectedFixture {
  name: string;
  file: string;
  targetFile: string;
  contextFile?: string;
  valid: boolean;
  issues: ExpectedIssue[];
  resolved?: {
    destination?: string;
    /** Compared when present: the fixtures of the formats. */
    width?: number;
    height?: number;
    durationFrames: number;
    /** Words of the composition compared by index: what is written and the frames. */
    words?: { index: number; text: string; startFrame: number; endFrame: number }[];
    /** v2 fixtures: the document version and the resolved audio (compared when present). */
    version?: number;
    music?: unknown;
    sonify?: unknown;
    scenes: { id: string; startFrame: number; endFrame: number; transition?: unknown; props?: unknown; layers?: { id: string; props: unknown }[] }[];
  };
}

function readJson(path: string): any {
  return JSON.parse(readFileSync(path, 'utf8'));
}

export function listExpected(folder: string): ExpectedFixture[] {
  const dir = join(fixturesRoot, folder);
  return readdirSync(dir)
    .filter((f) => f.endsWith('.expected.json'))
    .sort()
    .map((f) => {
      const file = join(dir, f);
      const raw = readJson(file);
      const target = raw.document ?? raw.manifest;
      return {
        name: `${folder}/${f.replace(/\.expected\.json$/, '')}`,
        file,
        targetFile: join(dir, target),
        contextFile: raw.context ? join(dir, raw.context) : undefined,
        valid: raw.valid,
        issues: raw.issues,
        resolved: raw.resolved,
      };
    });
}

export function loadContext(contextFile: string): ValidationContext {
  const raw = readJson(contextFile);
  const base = dirname(contextFile);
  const manifest = readJson(join(base, raw.manifestFile)) as AnimationManifest;
  const transcripts = (raw.transcriptFiles as string[]).map((f) => readJson(join(base, f)));
  return {
    manifest,
    transcripts,
    narrations: raw.narrations,
    assets: raw.assets,
    fonts: raw.fonts,
    tracks: raw.tracks ?? [],
  };
}

/** Canonical key of an issue trio for set comparison. */
export function trio(issue: ExpectedIssue): string {
  return `${issue.severity} ${issue.code} ${JSON.stringify(issue.path)}`;
}
