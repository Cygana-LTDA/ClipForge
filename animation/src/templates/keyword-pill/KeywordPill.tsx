import { HandleView } from '../../elements/label/handle-watermark/HandleWatermark.tsx';
import { keywordPillScale } from '../../elements/text/caption/CaptionView.tsx';
import { useColor, useFontFamily } from '../../runtime/environment.tsx';
import { useFrame } from '../../runtime/frame-context.tsx';
import { textMark } from '../../runtime/text-marks.ts';
import { Backdrop, TemplateCaptionView } from '../shared/Backdrop.tsx';
import { hookBrightness, hookFontSize, hookText, hookTokens, shade } from './hook.ts';
import type { KeywordPillHook, KeywordPillProps } from './manifest.ts';

/** Frames after the scene start at which the keyword pill pops in (the title is readable from frame 0). */
const PILL_DELAY = 6;
/**
 * Hard (unblurred) shadow, drawn only while the hook is at full brightness. The hook dims by darkening its colors
 * (hook.ts `shade`, opaque): translucent text or a group `opacity` breaks the double-render determinism in
 * chrome-headless-shell (see `shade`).
 */
const HOOK_SHADOW = '0 5px 0 rgba(0,0,0,0.65)';
/** Symmetric insets: the hook is centered on 540 and stays near the conservative side margins. */
const HOOK_INSET = 160;

/** The hook title: plain words and ONE colored pill around the keyword, dimming after `showFrames`. */
function Hook({ hook, glued }: { hook: KeywordPillHook; glued: boolean }) {
  const frame = useFrame();
  const pillColor = useColor(hook.pillColor);
  const keywordColor = useColor(hook.keywordColor);
  const textColor = useColor(hook.textColor);
  const family = useFontFamily('display');
  const tokens = hookTokens(hook.text, glued);
  const visibleLength = [...hookText(tokens)].length;
  const fontSize = hook.size ?? hookFontSize(visibleLength);
  const brightness = hookBrightness(frame, hook.showFrames, hook.dimFrames, hook.dimTo);
  // Once dimmed the hook is backdrop, not content (the pill caption carries the reading): `decorative` keeps the
  // minimum safe area and size rules but skips the contrast rule, which a deliberately dark title would fail.
  const mark = { prop: '/hook/text', place: '/hook/y', maxLines: 3, ...(brightness < 1 ? { role: 'decorative' as const } : {}) };
  const pillScale = keywordPillScale(frame - PILL_DELAY);
  return (
    <div
      style={{
        position: 'absolute',
        left: HOOK_INSET,
        right: HOOK_INSET,
        top: hook.y,
        display: 'flex',
        flexWrap: 'wrap',
        justifyContent: 'center',
        alignItems: 'baseline',
        columnGap: '0.28em',
        rowGap: '0.16em',
        fontFamily: family,
        fontSize,
        fontWeight: 900,
        lineHeight: 1.12,
        letterSpacing: '-0.01em',
        transform: 'translateY(-50%)',
      }}
    >
      {tokens.map((token, index) => {
        if (token.kind === 'break') return <div key={index} style={{ flexBasis: '100%', height: 0 }} />;
        const plain = { display: 'inline-block', color: shade(textColor, brightness), textShadow: brightness === 1 ? HOOK_SHADOW : undefined };
        const word = (
          <span
            key={index}
            {...textMark(mark)}
            style={
              token.keyword
                ? {
                    display: 'inline-block',
                    color: shade(keywordColor, brightness),
                    background: shade(pillColor, brightness),
                    borderRadius: '0.5em',
                    padding: '0.04em 0.28em 0.1em',
                    transform: `scale(${pillScale.toFixed(5)})`,
                  }
                : plain
            }
          >
            {token.text}
          </span>
        );
        if (token.lead === undefined && token.tail === undefined) return word;
        const beside = (text: string | undefined) => text !== undefined && <span {...textMark(mark)} style={plain}>{text}</span>;
        // One item of the row, so a line never breaks between the pill and its comma.
        return (
          <span key={index} style={{ display: 'inline-flex', alignItems: 'baseline', columnGap: '0.05em' }}>
            {beside(token.lead)}
            {word}
            {beside(token.tail)}
          </span>
        );
      })}
    </div>
  );
}

/** keyword-pill.scene v1. */
export function KeywordPill({ props, captionVersion = 1, glued = false }: { props: KeywordPillProps; captionVersion?: number; glued?: boolean }) {
  const family = useFontFamily('display');
  const watermarkColor = useColor('fg');
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Backdrop broll={props.broll} background={props.background} />
      {props.hook && <Hook hook={props.hook} glued={glued} />}
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
      {props.handle !== undefined && (
        <HandleView handle={props.handle} x={540} y={1500} align="center" size={30} opacity={0.65} color={watermarkColor} fontFamily={family} mark={{ prop: '/handle', role: 'decorative', maxLines: 1 }} />
      )}
    </div>
  );
}

/** keyword-pill.scene v2: the caption follows text.caption v5. */
export function KeywordPillV2({ props }: { props: KeywordPillProps }) {
  return <KeywordPill props={props} captionVersion={5} />;
}

/** keyword-pill.scene v3: the caption follows text.caption v7. */
export function KeywordPillV3({ props }: { props: KeywordPillProps }) {
  return <KeywordPill props={props} captionVersion={7} />;
}

/** keyword-pill.scene v4: what touches the keyword stays beside its pill. */
export function KeywordPillV4({ props }: { props: KeywordPillProps }) {
  return <KeywordPill props={props} captionVersion={7} glued />;
}
