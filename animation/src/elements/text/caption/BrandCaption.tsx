import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { activeChunk, captionChunks, chunkRules, displayWord } from './chunks.ts';
import { chunkEntrance } from './CaptionView.tsx';
import { brandCaptionSize, CAPTION_SIDE_INSET, CAPTION_WIDTH } from './layout.ts';
import type { CaptionPropsV2, CaptionTone } from './manifest.ts';

const Y = 1220;
const SIZE = 64;

/**
 * Caption in the type of the brand (text.caption v2): bare words (`phrase`), or the pill of a phase of the
 * story, with the pair of colors of the surface it is on. It enters the same way in every brand: a caption
 * is read, so it has no gesture of its own (docs/identidade-animacao-lotus.md).
 */
export function BrandCaption({ props, words: maxWords, tone }: { props: CaptionPropsV2; words: number; tone?: CaptionTone }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  const words = useNarrationWords();
  const { look } = useBrand();
  const surface = useSurface();
  const textColor = useColor(props.color);
  const fontFamily = useFontFamily('display');
  const start = absoluteFrame - frame;
  // The rules of punch are the plain ones: a merge never goes over the word limit.
  const chunk = activeChunk(captionChunks(words, start, start + durationInFrames, chunkRules('punch', props.maxWords ?? maxWords)), absoluteFrame);
  if (!chunk) return <FullFrameGuard />;
  const texts = chunk.words.map((word) => displayWord(word.text, 'pill', props.textCase));
  const pair = tone && surface.caption[tone];
  const padding = pair ? 0.5 : 0;
  const fontSize = brandCaptionSize(texts.join(' '), props.size ?? SIZE, padding);
  const { opacity, dy } = chunkEntrance('pill', absoluteFrame - chunk.showFrom);
  return (
    <>
      <div style={{ position: 'absolute', left: CAPTION_SIDE_INSET, width: CAPTION_WIDTH, top: props.y ?? Y, display: 'flex', justifyContent: 'center', opacity, transform: `translateY(-50%) translateY(${dy.toFixed(3)}px)` }}>
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            columnGap: '0.26em',
            fontFamily,
            fontSize,
            fontWeight: look.title.weight,
            lineHeight: 1.2,
            whiteSpace: 'nowrap',
            color: pair ? pair.ink : textColor,
            // At most the radius of one line: two lines in a full pill would touch the curve.
            ...(pair && { background: pair.fill, padding: `0.16em ${padding}em 0.22em`, borderRadius: Math.min(look.pill.radius, fontSize * 0.79) }),
            ...(pair?.ring && { boxShadow: `0 0 0 ${pair.ring.width}px ${pair.ring.color}` }),
          }}
        >
          {chunk.words.map((word, i) => (
            <span key={word.index} {...textMark({ prop: '/mode', place: '/y', role: 'caption' })}>
              {texts[i]}
            </span>
          ))}
        </div>
      </div>
      <FullFrameGuard />
    </>
  );
}
