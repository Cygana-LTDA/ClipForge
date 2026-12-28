import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo, useSceneHeld } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useTitleFace } from '../shared/face.ts';
import { KERNING_OFF } from '../shared/glyphs.ts';
import { activeChunk, captionChunks, displayWord, type ChunkRules } from './chunks.ts';
import { chunkEntrance } from './CaptionView.tsx';
import { brandCaptionBox, brandCaptionLines, captionColors } from './layout.ts';
import type { CaptionPropsV2, CaptionTone } from './manifest.ts';

/**
 * Caption in the type of the brand (text.caption v2): bare words (`phrase`), or the pill of a phase of the
 * story, with the pair of colors of the surface it is on. It enters the same way in every brand: a caption
 * is read, so it has no gesture of its own (docs/planos/identidade-animacao-lotus.md).
 */
export function BrandCaption({ props, rules, tone }: { props: CaptionPropsV2; rules: ChunkRules; tone?: CaptionTone }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  // As in ContainerCaption: nothing in the outgoing scene of a transition.
  const held = useSceneHeld();
  const words = useNarrationWords();
  const { look } = useBrand();
  const { horizontal } = useScreen();
  const face = useTitleFace();
  const surface = useSurface();
  const textColor = useColor(captionColors('pill', props, 7, useBrand().colors).text);
  const bandColor = useColor(props.bandColor ?? 'bg');
  const fontFamily = useFontFamily('display');
  const start = absoluteFrame - frame;
  const chunk = activeChunk(captionChunks(words, start, start + durationInFrames, rules), absoluteFrame);
  if (held || !chunk) return <FullFrameGuard />;
  // The band of `phrase` is the pill of a phase in the color the document chose.
  const pair = tone ? surface.caption[tone] : props.bandColor === undefined ? undefined : { fill: bandColor, ink: textColor, ring: undefined };
  const box = brandCaptionBox(horizontal);
  const texts = chunk.words.map((word) => displayWord(word.text, 'pill', props.textCase));
  const { size, lines } = brandCaptionLines(face, texts, props.size ?? box.size, pair !== undefined, box);
  const { opacity, dy } = chunkEntrance('pill', absoluteFrame - chunk.showFrom);
  const { padding, lineHeight, width } = box;
  return (
    <>
      {/* A new node on every frame: reused, the curve of the pill and of its ring kept the antialiasing of the frame drawn before (docs/index.html#animacao-pacote). */}
      <div key={absoluteFrame} style={{ position: 'absolute', left: (props.x ?? box.x) - width / 2, width, top: props.y ?? box.y, display: 'flex', justifyContent: props.align === 'left' ? 'flex-start' : 'center', opacity, transform: `translateY(-50%) translateY(${dy.toFixed(3)}px)` }}>
        <div
          style={{
            ...KERNING_OFF,
            fontFamily,
            fontSize: size,
            fontWeight: face.weight,
            lineHeight,
            textAlign: props.align ?? 'center',
            whiteSpace: 'pre',
            color: pair ? pair.ink : textColor,
            // At most the radius of one line: two lines in a full pill would touch the curve.
            ...(pair && {
              background: pair.fill,
              padding: `${padding.top}em ${padding.x}em ${padding.bottom}em`,
              borderRadius: Math.min(look.pill.radius, (size * (lineHeight + padding.top + padding.bottom)) / 2),
            }),
            ...(pair?.ring && { boxShadow: `0 0 0 ${pair.ring.width}px ${pair.ring.color}` }),
          }}
        >
          {lines.map((line, l) => (
            <div key={l}>
              {line.words.map((word, w) => (
                <span key={word.index}>
                  {w > 0 && ' '}
                  <span {...textMark({ prop: '/mode', place: '/y', role: 'caption' })}>{word.text}</span>
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
      <FullFrameGuard />
    </>
  );
}
