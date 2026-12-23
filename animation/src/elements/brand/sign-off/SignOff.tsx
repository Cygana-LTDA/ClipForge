import { BRAND_LOGOS } from '../../../brand/logos.data.ts';
import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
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
  const surface = useSurface();
  const display = useFontFamily('display');
  const logo = BRAND_LOGOS[brand.id]?.[surface.logo]?.[props.logo];
  // No fallback: a name set in type is not the logo (the manual forbids redrawing it).
  if (!logo) throw new Error(`runtime.render_failed: o kit da marca ${brand.id} não tem logotipo em vetor para a superfície ${surface.name}`);
  const box = logoBox(logo, props.logo);
  const textTop = props.y + box.height / 2 + 56;
  const parts = props.slogan !== undefined && props.site !== undefined ? 2 : 1;
  return (
    <>
      <svg
        {...objectMark({ name: 'logotipo', key: true })}
        width={box.width}
        height={box.height}
        viewBox={logo.viewBox}
        role="img"
        aria-label={brand.name}
        style={{ position: 'absolute', left: CENTER_X - box.width / 2, top: props.y - box.height / 2 }}
        dangerouslySetInnerHTML={{ __html: logo.body }}
      />
      <div style={{ position: 'absolute', left: CENTER_X - WIDTH / 2, top: textTop, width: WIDTH, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 40, fontFamily: display, color: surface.ink, textAlign: 'center' }}>
        {props.slogan !== undefined && (
          <div {...textMark(SLOGAN)} style={{ fontSize: 48, fontWeight: 500, lineHeight: 1.2, whiteSpace: 'pre-wrap', textWrap: 'balance', ...part(0, parts, { start: SLOGAN_AT }) }}>
            {props.slogan}
          </div>
        )}
        {props.site !== undefined && (
          <div style={{ background: surface.block.fill, color: surface.block.ink, borderRadius: brand.look.pill.radius, padding: '20px 44px', ...part(parts - 1, parts, { start: SITE_AT }) }}>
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
