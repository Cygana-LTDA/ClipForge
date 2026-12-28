import { useColor, useFontFamily } from '../../runtime/environment.tsx';
import { useFrame } from '../../runtime/frame-context.tsx';
import { hookText, hookTokens } from '../keyword-pill/hook.ts';
import { Backdrop, TemplateCaptionView } from '../shared/Backdrop.tsx';
import type { HookRevealProps } from './hook-reveal.manifest.ts';
import { KEYWORD_YELLOW, Statement } from './Statement.tsx';
import { revealState, STORY_TEXT_INSET, statementSize } from './timing.ts';

/** Of the versions without `y`. */
const CENTER_Y = 760;

/** story.hook-reveal v1. */
export function HookReveal({ props, captionVersion = 1, glued = false }: { props: HookRevealProps; captionVersion?: number; glued?: boolean }) {
  const frame = useFrame();
  const family = useFontFamily('display');
  const white = useColor('fg');
  const keywordColor = useColor(props.keywordColor ?? (captionVersion >= 5 ? 'accentHi' : KEYWORD_YELLOW));
  const state = revealState(frame, props.revealAt);
  const revealText = hookText(hookTokens(props.reveal, glued));
  const box = { position: 'absolute', left: STORY_TEXT_INSET, right: STORY_TEXT_INSET, top: props.y ?? CENTER_Y } as const;
  const place = props.y === undefined ? {} : { place: '/y' };
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <Backdrop broll={props.broll} background={props.background} />
      {state.hookOpacity > 0 && (
        <div style={{ ...box, opacity: state.hookOpacity, transform: `translateY(-50%) scale(${state.hookScale.toFixed(5)})` }}>
          <Statement source={props.hook} size={statementSize(props.hook)} color={white} keywordColor={white} family={family} mark={{ prop: '/hook', ...place, maxLines: 3 }} glued={glued} />
        </div>
      )}
      {state.revealOpacity > 0 && (
        <div style={{ ...box, opacity: state.revealOpacity, transform: `translateY(-50%) scale(${state.revealScale.toFixed(5)})` }}>
          <Statement source={props.reveal} size={statementSize(revealText)} color={white} keywordColor={keywordColor} family={family} mark={{ prop: '/reveal', ...place, maxLines: 3 }} glued={glued} />
        </div>
      )}
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
    </div>
  );
}

/** story.hook-reveal v2: the caption follows text.caption v5. */
export function HookRevealV2({ props }: { props: HookRevealProps }) {
  return <HookReveal props={props} captionVersion={5} />;
}

/** story.hook-reveal v3: the caption follows text.caption v7. */
export function HookRevealV3({ props }: { props: HookRevealProps }) {
  return <HookReveal props={props} captionVersion={7} />;
}

/** story.hook-reveal v4: at `y`, with what touches the keyword kept against it. */
export function HookRevealV4({ props }: { props: HookRevealProps }) {
  return <HookReveal props={props} captionVersion={7} glued />;
}
