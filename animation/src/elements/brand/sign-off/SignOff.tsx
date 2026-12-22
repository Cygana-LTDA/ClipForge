import { BRAND_LOGOS } from '../../../brand/logos.data.ts';
import { useBrand, useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useGesture } from '../../shared/gesture.tsx';
import { CENTER_X, logoBox, SITE_AT, SLOGAN_AT } from './logic.ts';
import { signOffEntry, type SignOffProps } from './manifest.ts';

const SLOGAN = { prop: '/slogan', place: '/y', maxLines: signOffEntry.props.slogan.maxLines } as const;
const SITE = { prop: '/site', place: '/y', maxLines: 1 } as const;
const WIDTH = 680;

/** brand.sign-off v1. */
export function SignOff({ props }: { props: SignOffProps }) {
  const brand = useBrand();
  const part = useGesture();
  const { pill } = brand.look;
  const fg = useColor('fg');
  const pillFill = useColor(pill.fill);
  const pillInk = useColor(pill.ink);
  const display = useFontFamily('display');
  const logo = BRAND_LOGOS[brand.id]?.[props.logo];
  // No fallback: a name set in type is not the logo (the manual forbids redrawing it).
  if (!logo) throw new Error(`runtime.render_failed: o kit da marca ${brand.id} não tem logotipo em vetor`);
  const box = logoBox(logo, props.logo);
  const textTop = props.y + box.height / 2 + 56;
  const parts = props.slogan !== undefined && props.site !== undefined ? 2 : 1;
  return (
    <>
      <svg
        width={box.width}
        height={box.height}
        viewBox={logo.viewBox}
        role="img"
        aria-label={brand.name}
        style={{ position: 'absolute', left: CENTER_X - box.width / 2, top: props.y - box.height / 2 }}
        dangerouslySetInnerHTML={{ __html: logo.body }}
      />
      <div style={{ position: 'absolute', left: CENTER_X - WIDTH / 2, top: textTop, width: WIDTH, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 40, fontFamily: display, color: fg, textAlign: 'center' }}>
        {props.slogan !== undefined && (
          <div {...textMark(SLOGAN)} style={{ fontSize: 48, fontWeight: 500, lineHeight: 1.2, whiteSpace: 'pre-wrap', textWrap: 'balance', ...part(0, parts, { start: SLOGAN_AT }) }}>
            {props.slogan}
          </div>
        )}
        {props.site !== undefined && (
          <div style={{ background: pillFill, color: pillInk, borderRadius: pill.radius, padding: '20px 44px', ...part(parts - 1, parts, { start: SITE_AT }) }}>
            <span {...textMark(SITE)} style={{ fontSize: 40, fontWeight: 600, lineHeight: 1.2, whiteSpace: 'nowrap' }}>
              {props.site}
            </span>
          </div>
        )}
      </div>
      <FullFrameGuard />
    </>
  );
}
