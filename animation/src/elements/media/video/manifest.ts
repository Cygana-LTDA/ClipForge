import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { MEDIA_LOOK_FIELDS, MEDIA_LOOK_HORIZONTAL, MEDIA_RECT_FIELDS, MEDIA_RECT_HORIZONTAL, type MediaLookProps, type MediaRectProps } from '../shared.ts';

/**
 * `media.video` v1 (VideoLayer): a project video drawn from FRAMES PRE-EXTRACTED
 * BY FFMPEG. The runtime never decodes video in Chromium (docs/index.html#animacao-principios): the renderer extracts one image per 30 fps frame before the first seek
 * (animation/render/lib/video-frames.mjs) and the element shows the image of
 * the current frame, from `startSeconds`, at real speed, without audio (the
 * video's sound is not part of the mix). With `loop` the video wraps around;
 * without it the last frame is held.
 */
export const videoEntry = defineEntry({
  id: 'media.video',
  version: 1,
  name: 'Vídeo',
  description: 'Vídeo do projeto desenhado a partir de quadros extraídos pelo FFmpeg (sem áudio), com início, repetição e escurecimento.',
  category: 'media',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    asset: { type: 'asset', required: true, kinds: ['video'], label: 'Vídeo' },
    startSeconds: { type: 'number', required: false, default: 0, min: 0, max: 3600, label: 'Início no vídeo (s)' },
    loop: { type: 'boolean', required: false, default: true, label: 'Repetir' },
    ...MEDIA_RECT_FIELDS,
    ...MEDIA_LOOK_FIELDS,
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: { ...MEDIA_RECT_HORIZONTAL, ...MEDIA_LOOK_HORIZONTAL },
    },
  },
});

export interface VideoProps extends MediaRectProps, MediaLookProps {
  background: string;
  asset: string;
  startSeconds: number;
  loop: boolean;
}
