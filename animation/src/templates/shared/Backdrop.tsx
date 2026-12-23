import { Broll } from '../../elements/media/MediaView.tsx';
import { ContainerCaption } from '../../elements/text/caption/Caption.tsx';
import { useColor } from '../../runtime/environment.tsx';
import { REFERENCE_CAPTION_Y, type BackdropProps, type TemplateCaption } from './fields.ts';

/** Solid background plus the optional B-roll: the bottom layer of every F5 media template. */
export function Backdrop({ broll, background }: BackdropProps) {
  const fill = useColor(background);
  return (
    <div style={{ position: 'absolute', inset: 0, background: fill }}>
      {broll && <Broll broll={broll} background={fill} />}
    </div>
  );
}

/** The narration caption of a media template (`none` draws nothing); window = the scene. `version`: the `text.caption` it follows. */
export function TemplateCaptionView({ caption, version }: { caption: TemplateCaption; version?: number }) {
  if (caption.mode === 'none') return null;
  // Own compositing layer: with a moving B-roll underneath and any other color change on the page (the dimming
  // keyword-pill hook), the caption's translucent text-shadow was re-rasterized with ±2 levels of difference
  // depending on the previous frame (seek order) in chrome-headless-shell, breaking docs/index.html#animacao-pacote.
  return (
    <div style={{ position: 'absolute', inset: 0, willChange: 'transform' }}>
      <ContainerCaption mode={caption.mode} props={{ ...caption, y: caption.y ?? REFERENCE_CAPTION_Y }} mark={{ prop: '/caption/mode', place: '/caption/y', role: 'caption' }} version={version} />
    </div>
  );
}
