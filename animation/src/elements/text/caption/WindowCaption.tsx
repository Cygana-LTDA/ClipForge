import { useFontFamily, useSurface, useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo, useSceneHeld } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCardStyle, WindowDots } from '../../shared/card.tsx';
import { useTitleFace } from '../shared/face.ts';
import { KERNING_OFF } from '../shared/glyphs.ts';
import { captionChunks, displayWord, type ChunkRules } from './chunks.ts';
import { chunkEntrance } from './CaptionView.tsx';
import { brandCaptionBox, WIDE_WINDOW_CAPTION, WINDOW_CAPTION, windowCaptionLines } from './layout.ts';
import type { CaptionPropsV2 } from './manifest.ts';

/**
 * Caption inside a small desktop window (text.caption v2, mode `window`), with the keywords in the accent of
 * the card. The window is one object from the first word to the last: it enters once and keeps its size, and
 * only the words change in it, because a frame that jumps with every block takes the eye off the words.
 */
export function WindowCaption({ props, rules }: { props: CaptionPropsV2; rules: ChunkRules }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  // As in ContainerCaption: nothing in the outgoing scene of a transition.
  const held = useSceneHeld();
  const words = useNarrationWords();
  const { horizontal } = useScreen();
  const box = horizontal ? WIDE_WINDOW_CAPTION : WINDOW_CAPTION;
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const { card } = useSurface();
  const cardStyle = useCardStyle();
  const accent = useColor(props.keywordColor ?? card.accent);
  const start = absoluteFrame - frame;
  const chunks = captionChunks(words, start, start + durationInFrames, rules);
  const first = chunks[0];
  if (held || !first || absoluteFrame < first.showFrom || absoluteFrame >= chunks[chunks.length - 1].showUntil) return <FullFrameGuard />;
  // In a pause the last words stay: an empty window would look like something that failed to load.
  const chunk = chunks.filter((candidate) => candidate.showFrom <= absoluteFrame).pop()!;
  const { opacity, dy } = chunkEntrance('pill', absoluteFrame - first.showFrom);
  const { width, height, bar, padding, lineHeight } = box;
  const { size, lines } = windowCaptionLines(face, chunk.words.map((word) => displayWord(word.text, 'pill', props.textCase)), props.size ?? box.size, box);
  const keywords = new Set(props.keywords ?? []);
  return (
    <>
      <div
        style={{
          ...cardStyle,
          position: 'absolute',
          left: (props.x ?? brandCaptionBox(horizontal).x) - width / 2,
          top: (props.y ?? box.y) - height / 2,
          width,
          height,
          boxSizing: 'border-box',
          // Only while it enters: a transform that stays makes the pixels depend on the frame drawn before.
          ...(opacity < 1 && { opacity }),
          ...(dy !== 0 && { transform: `translateY(${dy.toFixed(3)}px)` }),
        }}
      >
        <WindowDots size={14} style={{ height: bar, paddingLeft: padding }} />
        <div style={{ ...KERNING_OFF, position: 'absolute', left: 0, right: 0, top: bar, bottom: padding / 2, display: 'flex', flexDirection: 'column', justifyContent: 'center', padding: `0 ${padding}px`, fontFamily, fontSize: size, fontWeight: face.weight, lineHeight, whiteSpace: 'pre', color: card.ink }}>
          {lines.map((line, l) => (
            <div key={l}>
              {line.words.map((word, w) => (
                <span key={word.index}>
                  {w > 0 && ' '}
                  <span {...textMark({ prop: '/mode', place: '/y', role: 'caption' })} style={keywords.has(chunk.words[word.index].index) ? { color: accent } : undefined}>
                    {word.text}
                  </span>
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
