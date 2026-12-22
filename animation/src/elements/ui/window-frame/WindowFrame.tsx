import { useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { alphaHex, Crop, useCardStyle, WindowDots } from '../../shared/card.tsx';
import { useGesture } from '../../shared/gesture.tsx';
import type { WindowFrameProps } from './manifest.ts';

const BAR = 76;
const DOT = 18;

/** ui.window-frame v1. */
export function WindowFrame({ props }: { props: WindowFrameProps }) {
  const card = useCardStyle();
  const part = useGesture();
  const body = useFontFamily('body');
  const mono = useFontFamily('mono');
  const surface = useSurface();
  const field = `${surface.card.ink}${alphaHex(0.08)}`;
  const { x, y, width, height, bar, title } = props;
  const barHeight = bar === 'none' ? 0 : BAR;
  return (
    <>
      {/* The whole window moves with what is in it; the layer inside keeps the frame's coordinates. */}
      <div style={{ position: 'absolute', left: 0, top: 0, width: 1080, height: 1920, ...part(props.index, Math.max(props.count, props.index + 1), { exit: props.exit, box: props }) }}>
        <Crop rect={props} style={{ background: card.background, borderRadius: card.borderRadius }}>
          {bar !== 'none' && (
            <WindowDots size={DOT} style={{ position: 'absolute', left: x, top: y, width, height: BAR, padding: '0 28px' }}>
              {title !== undefined && (
                <div style={{ marginLeft: 14, flex: 1, minWidth: 0, display: 'flex', ...(bar === 'browser' ? { background: field, borderRadius: 999, padding: '8px 26px' } : {}) }}>
                  <span
                    {...textMark({ prop: '/title', place: '/y', role: 'secondary', maxLines: 1 })}
                    // An address is drawn data (mono); the title of a window is text of the brand.
                    style={{ fontFamily: bar === 'browser' ? mono : body, fontWeight: 500, fontSize: 32, lineHeight: '40px', color: surface.card.inkSoft, whiteSpace: 'nowrap' }}
                  >
                    {title}
                  </span>
                </div>
              )}
            </WindowDots>
          )}
          <Crop rect={{ x, y: y + barHeight, width, height: height - barHeight }}>
            <HostedLayer id={props.content} />
          </Crop>
        </Crop>
        <div style={{ position: 'absolute', left: x, top: y, width, height, boxSizing: 'border-box', border: card.border, borderRadius: card.borderRadius }} />
      </div>
      <FullFrameGuard />
    </>
  );
}

WindowFrame.hosts = (props: WindowFrameProps) => [props.content];
