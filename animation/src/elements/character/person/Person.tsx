import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useEnvironment } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { CharacterShapes, ShadowGradient } from '../CharacterSvg.tsx';
import { brandLighting, personShapes } from './logic.ts';
import type { PersonProps } from './manifest.ts';

const HEX = /^#[0-9a-fA-F]{6}$/;

/**
 * character.person v1: one full-frame SVG with the person's display list
 * (logic.ts → rig/body.ts). No text, so no textMark. The frame guard at the end
 * re-rasters the whole frame on every seek (references/new-template.md,
 * "Armadilhas"): the rig changes a little everywhere on every frame.
 */
export function Person({ props }: { props: PersonProps }) {
  const { frame, absoluteFrame } = useFrameInfo();
  const { colors } = useEnvironment();
  const words = useNarrationWords();
  const color = (token: string) => {
    if (HEX.test(token)) return token.toUpperCase();
    const value = colors[token];
    if (value === undefined) throw new Error(`runtime.render_failed: token de cor "${token}" fora da marca`);
    return value.toUpperCase();
  };
  const layerStart = absoluteFrame - frame;
  const key = `cp${layerStart}x${props.x}`;
  const shapes = personShapes(props, frame, words, layerStart, color, key);
  const gradient = `${key}-ao`;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }}>
        <defs>
          <ShadowGradient id={gradient} color={brandLighting(color, props.rim).dark} />
        </defs>
        <CharacterShapes shapes={shapes} gradientId={gradient} />
        {/* Frame guard inside this SVG (StrokeLayer.tsx): keyed by the absolute frame, re-rasters the whole frame. */}
        <rect key={absoluteFrame} x={0} y={0} width={1080} height={1920} fill="#000" fillOpacity={0} />
      </svg>
      <FullFrameGuard />
    </div>
  );
}
