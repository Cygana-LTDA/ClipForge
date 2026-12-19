// FFmpeg argument builders for the encoder comparison (item 6) and the AMF
// stability run (item 7). Pure: returns argument arrays, spawns nothing.
//
// Settings come from docs/index.html#animacao-render-input. Frames from Chromium are
// full-range sRGB/BT.601-ish RGB; they are converted once to limited-range
// BT.709 yuv420p and tagged, so every encoder receives identical YUV (§6.6 "Cor").

// FFmpeg 9 takes colour metadata from the frames: `-color_primaries`/`-color_trc`
// alone left the MP4 with primaries and transfer "unknown" (measured
// 2026-12-11), so the frames are stamped with setparams and the CLI tags stay
// as a second, harmless layer.
export const TAG_FILTER = 'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv';
export const COLOR_FILTER = 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,' + TAG_FILTER;
export const COLOR_TAGS = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];

// Delivery profile, verbatim from §6.11.
export function deliveryX264() {
  return ['-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
    '-maxrate', '16M', '-bufsize', '32M', '-g', '30', '-keyint_min', '30', '-sc_threshold', '0', '-bf', '2'];
}

// Draft profile alternatives from §6.11.
export function draftAmf({ bitrate = '14M', maxrate = '16M' } = {}) {
  return ['-c:v', 'h264_amf', '-usage', 'transcoding', '-quality', 'quality', '-rc', 'vbr_peak',
    '-b:v', String(bitrate), '-maxrate', String(maxrate), '-bufsize', String(maxrate), '-profile:v', 'high', '-g', '30', '-pix_fmt', 'yuv420p'];
}

export function draftX264() {
  return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-g', '30'];
}

// Same-bitrate comparison: every encoder targets `bps` with a 1.5x peak, so
// quality differences come from the encoder and not from the rate control budget.
export function matchedBitrate(encoder, bps, preset) {
  const rate = String(Math.round(bps));
  const peak = String(Math.round(bps * 1.5));
  const buffer = String(Math.round(bps * 2));
  if (encoder === 'h264_amf') {
    return ['-c:v', 'h264_amf', '-usage', 'transcoding', '-quality', 'quality', '-rc', 'vbr_peak',
      '-b:v', rate, '-maxrate', peak, '-bufsize', buffer, '-profile:v', 'high', '-g', '30', '-pix_fmt', 'yuv420p'];
  }
  if (encoder === 'libx264') {
    return ['-c:v', 'libx264', '-preset', preset ?? 'veryfast', '-b:v', rate, '-maxrate', peak, '-bufsize', buffer,
      '-profile:v', 'high', '-g', '30', '-pix_fmt', 'yuv420p'];
  }
  throw new Error('Encoder sem perfil de bitrate: ' + encoder);
}

// Full command: lossless YUV reference in, encoded MP4 out, progress on stdout.
export function encodeCommand(input, output, codecArgs, { threads } = {}) {
  return ['-hide_banner', '-nostdin', '-y', '-v', 'error', '-progress', 'pipe:1', '-i', input, '-vf', TAG_FILTER,
    ...(threads ? ['-threads', String(threads)] : []), ...codecArgs, ...COLOR_TAGS, '-an', '-movflags', '+faststart', output];
}

// Pairs frames by index, not by timestamp. The FFV1/MKV reference has 1 ms
// timestamps (0, 33, 67 ...) and the MP4 exact 1/30 s ones; matching on time
// paired neighbouring frames and gave ~31 dB PSNR for a crf 18 encode that is
// really ~50 dB (measured 2026-12-11). Both streams get the same time base and
// pts = frame number before the metric.
export const ALIGN = '[0:v]settb=1/30,setpts=N[d];[1:v]settb=1/30,setpts=N[r];';

// Quality of `distorted` against `reference`, both yuv420p of the same size.
// The ssim/psnr/libvmaf filters print their summaries on stderr; libvmaf takes
// the distorted stream first.
export function metricCommand(distorted, reference, metric, { threads = 6 } = {}) {
  const graph = {
    ssim: '[d][r]ssim',
    psnr: '[d][r]psnr',
    vmaf: '[d][r]libvmaf=n_threads=' + threads,
  }[metric];
  if (!graph) throw new Error('Métrica desconhecida: ' + metric);
  return ['-hide_banner', '-nostdin', '-i', distorted, '-i', reference, '-lavfi', ALIGN + graph, '-f', 'null', '-'];
}
