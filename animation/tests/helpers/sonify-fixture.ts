// Shared Sonify parity fixture (animation/fixtures/sonify/score.json): a minimal
// composition (only what the score reads) and the expected segments per scale.
// The TS test and the C# test (AnimationSonifyTests) both rebuild the score from
// `composition` and compare with `cases`. The file was generated once with
// generateSonifyFixture() from the resolved DataSound demo and is reviewed in Git
// like every other fixture: a change to the score must show up as a diff here.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ResolvedComposition, SonifyScale } from '../../src/composition/types.ts';
import { sonifyScore, type SonifySegment } from '../../src/audio/sonify.ts';
import { fixturesRoot } from './fixtures.ts';

export interface SonifyFixture {
  note: string;
  composition: {
    durationFrames: number;
    data: { id: string; curve: 'linear' | 'step'; points: [number, number][] }[];
    scenes: {
      id: string;
      kind: 'template';
      template: { id: string; version: number };
      startFrame: number;
      durationFrames: number;
      props: Record<string, unknown>;
    }[];
  };
  cases: { scale: SonifyScale; segments: SonifySegment[] }[];
}

export const SONIFY_FIXTURE = join(fixturesRoot, 'sonify', 'score.json');

export function loadSonifyFixture(): SonifyFixture {
  return JSON.parse(readFileSync(SONIFY_FIXTURE, 'utf8')) as SonifyFixture;
}

/** The fixture composition as the score sees it (the score reads only these fields). */
export function asComposition(fixture: SonifyFixture): ResolvedComposition {
  return {
    durationFrames: fixture.composition.durationFrames,
    data: fixture.composition.data,
    scenes: fixture.composition.scenes,
  } as unknown as ResolvedComposition;
}

export function generateSonifyFixture(composition: SonifyFixture['composition'], note: string): SonifyFixture {
  const fixture: SonifyFixture = { note, composition, cases: [] };
  for (const scale of ['series', 'screen', 'range'] as const) {
    fixture.cases.push({ scale, segments: sonifyScore(asComposition(fixture), scale) });
  }
  return fixture;
}
