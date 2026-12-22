import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo, useSceneHeld } from '../../../runtime/frame-context.tsx';
import type { TextMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { activeChunk, captionChunks, captionRules, type CaptionMode, type ChunkRules } from './chunks.ts';
import { CaptionView } from './CaptionView.tsx';
import { KEYWORD_DEFAULT_COLOR } from './layout.ts';
import { BrandCaption } from './BrandCaption.tsx';
import { WindowCaption } from './WindowCaption.tsx';
import type { CaptionFieldProps, CaptionProps, CaptionPropsV2 } from './manifest.ts';

const CAPTION_MARK: TextMark = { prop: '/mode', place: '/y', role: 'caption' };

/**
 * Caption of the current container (scene for a template, layer for an
 * element): its window is [absoluteFrame − frame, + durationInFrames), so a
 * caption layer shorter than its scene only shows the words said while it is
 * on. Shared by `text.caption` and the templates that embed a caption.
 */
export function ContainerCaption({ mode, props, mark, rules = captionRules({ mode, maxWords: props.maxWords }) }: { mode: CaptionMode; props: CaptionFieldProps; mark: TextMark; rules?: ChunkRules }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  // The outgoing scene of a transition is stopped while the narration goes on: its words were already said.
  const held = useSceneHeld();
  const words = useNarrationWords();
  const text = useColor(props.color);
  const keyword = useColor(props.keywordColor ?? KEYWORD_DEFAULT_COLOR[mode]);
  const upcoming = useColor(props.upcomingColor);
  const background = useColor('bg');
  const family = useFontFamily('display');
  const windowStart = absoluteFrame - frame;
  const chunks = captionChunks(words, windowStart, windowStart + durationInFrames, rules);
  if (held) return null;
  return (
    <CaptionView
      chunk={activeChunk(chunks, absoluteFrame)}
      frame={absoluteFrame}
      mode={mode}
      keywords={new Set(props.keywords ?? [])}
      textCase={props.textCase}
      y={props.y}
      size={props.size}
      colors={{ text, keyword, upcoming, background }}
      fontFamily={family}
      mark={mark}
    />
  );
}

function BrandOrPlain({ props, sense }: { props: CaptionPropsV2; sense: boolean }) {
  const rules = captionRules(props, sense);
  if (props.mode === 'phrase') return <BrandCaption props={props} rules={rules} />;
  if (props.mode === 'window') return <WindowCaption props={props} rules={rules} />;
  if (props.mode === 'pill' && props.tone) return <BrandCaption props={props} rules={rules} tone={props.tone} />;
  return <ContainerCaption mode={props.mode} props={props} mark={CAPTION_MARK} rules={rules} />;
}

/** text.caption v2. */
export function CaptionV2({ props }: { props: CaptionPropsV2 }) {
  return <BrandOrPlain props={props} sense={false} />;
}

/** text.caption v3, v2 with blocks that close a thought (sense.ts), and v4, with `align`. */
export function CaptionV3({ props }: { props: CaptionPropsV2 }) {
  return <BrandOrPlain props={props} sense />;
}

/** text.caption v1. */
export function Caption({ props }: { props: CaptionProps }) {
  return <ContainerCaption mode={props.mode} props={props} mark={CAPTION_MARK} />;
}
