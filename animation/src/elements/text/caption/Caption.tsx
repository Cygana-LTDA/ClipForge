import { useBrand, useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo, useSceneHeld } from '../../../runtime/frame-context.tsx';
import type { TextMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { activeChunk, captionChunks, captionRules, captionSense, type CaptionMode } from './chunks.ts';
import { CaptionView } from './CaptionView.tsx';
import { captionColors } from './layout.ts';
import { BrandCaption } from './BrandCaption.tsx';
import { WindowCaption } from './WindowCaption.tsx';
import type { CaptionFieldProps, CaptionProps, CaptionPropsV2 } from './manifest.ts';

const CAPTION_MARK: TextMark = { prop: '/mode', place: '/y', role: 'caption' };

/**
 * Caption of the current container (scene for a template, layer for an
 * element): its window is [absoluteFrame − frame, + durationInFrames), so a
 * caption layer shorter than its scene only shows the words said while it is
 * on. Shared by `text.caption` and the templates that embed a caption; `version`
 * is the one of `text.caption` it follows.
 */
export function ContainerCaption({ mode, props, mark, version = 1 }: { mode: CaptionMode; props: CaptionFieldProps; mark: TextMark; version?: number }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  // The outgoing scene of a transition is stopped while the narration goes on: its words were already said.
  const held = useSceneHeld();
  const words = useNarrationWords();
  const tokens = captionColors(mode, props, version, useBrand().colors);
  const text = useColor(tokens.text);
  const keyword = useColor(tokens.keyword);
  const upcoming = useColor(props.upcomingColor);
  const background = useColor('bg');
  const keywordText = useColor(tokens.keywordText);
  const outline = useColor(tokens.outline);
  const band = useColor(props.bandColor ?? 'bg');
  const family = useFontFamily('display');
  const windowStart = absoluteFrame - frame;
  const chunks = captionChunks(words, windowStart, windowStart + durationInFrames, captionRules({ ...props, mode }, captionSense(version)));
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
      colors={{ text, keyword, upcoming, background, keywordText, outline }}
      band={props.bandColor === undefined ? undefined : band}
      flat={props.bandColor !== undefined || props.over === 'light'}
      fontFamily={family}
      mark={mark}
    />
  );
}

function BrandOrPlain({ props, version }: { props: CaptionPropsV2; version: number }) {
  const rules = captionRules(props, captionSense(version));
  if (props.mode === 'phrase') return <BrandCaption props={props} rules={rules} />;
  if (props.mode === 'window') return <WindowCaption props={props} rules={rules} />;
  if (props.mode === 'pill' && props.tone) return <BrandCaption props={props} rules={rules} tone={props.tone} />;
  return <ContainerCaption mode={props.mode} props={props} mark={CAPTION_MARK} version={version} />;
}

/** text.caption v2. */
export function CaptionV2({ props }: { props: CaptionPropsV2 }) {
  return <BrandOrPlain props={props} version={2} />;
}

/** text.caption v3, v2 with blocks that close a thought (sense.ts), and v4, with `align`. */
export function CaptionV3({ props }: { props: CaptionPropsV2 }) {
  return <BrandOrPlain props={props} version={3} />;
}

/** text.caption v5: the blocks of the author, English words in the cut and the brand color in the highlight. v6 is v5 with `keywordTextColor`. */
export function CaptionV5({ props }: { props: CaptionPropsV2 }) {
  return <BrandOrPlain props={props} version={5} />;
}

/** text.caption v7: the band and the ground. */
export function CaptionV7({ props }: { props: CaptionPropsV2 }) {
  return <BrandOrPlain props={props} version={7} />;
}

/** text.caption v1. */
export function Caption({ props }: { props: CaptionProps }) {
  return <ContainerCaption mode={props.mode} props={props} mark={CAPTION_MARK} />;
}
