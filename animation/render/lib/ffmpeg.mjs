// FFmpeg/ffprobe argument builders and output parsers. Pure: nothing here
// spawns a process (encode.mjs does).
//
// Profiles: docs/index.html#animacao-render-input (profile table) and
// docs/index.html#animacao-render-input (profiles) + #animacao-renderer (F0: h264_amf for draft AND delivery,
// libx264 as the fallback and the path without an AMD GPU).

import { VERTICAL } from './format.mjs';

export const FPS = 30;

// Chromium frames are full-range RGB that the MJPEG/PNG decoder hands over as
// full-range BT.601 YUV. They are converted once to limited-range BT.709
// yuv420p. FFmpeg 9 takes colour metadata from the frames: the -color_* output
// options alone left primaries and transfer "unknown" in the MP4 (F0 item 6),
// so the frames are stamped with setparams and the CLI tags stay as a second,
// harmless layer.
export const TAG_FILTER = 'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv';
export const COLOR_FILTER = 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,' + TAG_FILTER;
export const COLOR_TAGS = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];

export const ENCODERS = Object.freeze(['h264_amf', 'libx264']);

// Video codec options per profile and encoder, verbatim from the contract.
// Every chunk starts with an IDR frame (it is its own encode) and libx264 keeps
// its default closed GOP, so the chunks concatenate with stream copy.
export function codecArgs(profile, encoder) {
  const key = profile + '/' + encoder;
  switch (key) {
    case 'draft/h264_amf':
      return ['-c:v', 'h264_amf', '-usage', 'transcoding', '-quality', 'quality', '-rc', 'vbr_peak',
        '-b:v', '14M', '-maxrate', '16M', '-bufsize', '16M', '-profile:v', 'high', '-g', '30'];
    case 'draft/libx264':
      return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-profile:v', 'high',
        '-g', '30', '-keyint_min', '30', '-sc_threshold', '0'];
    case 'delivery/h264_amf':
      return ['-c:v', 'h264_amf', '-usage', 'transcoding', '-quality', 'quality', '-rc', 'vbr_peak',
        '-b:v', '14M', '-maxrate', '16M', '-bufsize', '32M', '-profile:v', 'high', '-g', '30'];
    case 'delivery/libx264':
      return ['-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high',
        '-maxrate', '16M', '-bufsize', '32M', '-g', '30', '-keyint_min', '30', '-sc_threshold', '0', '-bf', '2'];
    default:
      throw new Error('Sem perfil de vídeo para ' + key);
  }
}

export function audioArgs(profile) {
  if (profile === 'draft') return ['-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2'];
  if (profile === 'delivery') return ['-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', '320k', '-ar', '48000', '-ac', '2'];
  throw new Error('Sem perfil de áudio para ' + profile);
}

const QUIET = ['-hide_banner', '-nostdin', '-v', 'error'];

// One chunk: captured JPEG (or PNG) bytes on stdin, closed-GOP MP4 out.
export function chunkEncodeArgs({ profile, encoder, imageFormat, output }) {
  const decoder = imageFormat === 'png' ? 'png' : 'mjpeg';
  return [...QUIET, '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', decoder, '-i', 'pipe:0',
    '-vf', COLOR_FILTER, ...codecArgs(profile, encoder), '-pix_fmt', 'yuv420p', ...COLOR_TAGS,
    '-an', '-f', 'mp4', output];
}

// Encoder probe: a few frames of a synthetic source at the output size through
// the exact codec options. h264_amf exists in many FFmpeg builds that run on
// machines without an AMD GPU; only a real encode tells whether it works.
export function encoderProbeArgs({ profile, encoder, width, height }) {
  return [...QUIET, '-f', 'lavfi', '-i', 'color=c=black:s=' + width + 'x' + height + ':r=' + FPS + ':d=0.2',
    '-frames:v', '3', '-vf', COLOR_FILTER, ...codecArgs(profile, encoder), '-pix_fmt', 'yuv420p', '-f', 'null', '-'];
}

// The concat list lives next to the chunks and names them relatively, which
// avoids quoting Windows paths in the concat demuxer syntax.
export function concatList(fileNames) {
  return fileNames.map(name => {
    if (!/^[A-Za-z0-9._-]+$/.test(name)) throw new Error('Nome de chunk inesperado: ' + name);
    return "file '" + name + "'";
  }).join('\n') + '\n';
}

// Stream copy of the chunks. With `faststart` the result is the final file
// (no audio); otherwise it is the video-only input of the mux step.
export function concatArgs({ list, output, faststart }) {
  return [...QUIET, '-y', '-f', 'concat', '-safe', '0', '-i', list, '-map', '0:v:0', '-c', 'copy',
    ...(faststart ? ['-movflags', '+faststart'] : []), '-f', 'mp4', output];
}

// The audio track of the input: the API's final mix (render-input v2) or the
// narration WAV (v1). null when the render has no audio.
export function audioTrack(audio) {
  if (audio === null || audio === undefined) return null;
  return audio.mix ?? audio.narration ?? null;
}

// Audio from frame 0, cut at the end of the document (`-t` on the audio input).
// The v2 mix already has the exact length; a shorter v1 narration just ends
// earlier; the video keeps every frame. Encoded per profile (audioArgs).
export function muxArgs({ video, audio, durationSeconds, profile, output }) {
  return [...QUIET, '-y', '-i', video, '-t', formatSeconds(durationSeconds), '-i', audio,
    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', ...audioArgs(profile),
    '-movflags', '+faststart', '-f', 'mp4', output];
}

// Overlay profile (render-input v3): the RGBA PNG captures, named by their
// index in the range (000000.png …), go into a MOV by stream copy. Measured in
// F5 against ProRes 4444 (yuva444p10le, prores_ks) on 90 frames with soft alpha
// edges: the copy is bit-exact in RGBA (max error 0; ProRes: alpha ±1 on edges,
// mean 0.58), takes ~70 ms instead of ~1.8 s and is half the size. The sequence
// composes the MOV with FFmpeg's overlay filter.
export const OVERLAY_PATTERN = '%06d.png';

export function overlayFrameName(index) {
  return String(index).padStart(6, '0') + '.png';
}

export function packOverlayArgs({ framesDir, output }) {
  return [...QUIET, '-y', '-f', 'image2', '-framerate', String(FPS), '-start_number', '0', '-c:v', 'png',
    '-i', framesDir.replace(/[\\/]+$/, '') + '/' + OVERLAY_PATTERN, '-map', '0:v:0', '-c:v', 'copy', '-an', '-f', 'mov', output];
}

// The checks the API applies to the overlay MOV: one PNG stream with alpha
// (rgba), the size of the frame, constant 30 fps, the exact frame count and no audio.
export function overlayProbeMismatches(probe, { width = VERTICAL.width, height = VERTICAL.height, frames }) {
  const problems = [];
  const expect = (label, actual, expected) => {
    if (actual !== expected) problems.push(label + ': esperado ' + JSON.stringify(expected) + ', obtido ' + JSON.stringify(actual));
  };
  expect('streams de vídeo', probe.videoStreams, 1);
  const v = probe.video;
  if (v) {
    expect('codec de vídeo', v.codec, 'png');
    expect('largura', v.width, width);
    expect('altura', v.height, height);
    expect('pix_fmt', v.pixFmt, 'rgba');
    if (v.rFrameRate === null || Math.abs(v.rFrameRate - FPS) > 1e-6 || v.avgFrameRate === null || Math.abs(v.avgFrameRate - FPS) > 1e-6) {
      problems.push('fps: esperado 30 constante, obtido r=' + v.rFrameRate + ' avg=' + v.avgFrameRate);
    }
    expect('quadros', v.frames, frames);
  }
  const duration = frames / FPS;
  if (probe.durationSeconds === null || Math.abs(probe.durationSeconds - duration) > 0.05) {
    problems.push('duração: esperado ' + duration.toFixed(3) + ' s ± 0,05, obtido ' + probe.durationSeconds);
  }
  expect('streams de áudio', probe.audioStreams, 0);
  return problems;
}

export function formatSeconds(seconds) {
  return seconds.toFixed(6).replace(/\.?0+$/, '');
}

export function probeArgs(file) {
  return ['-v', 'error', '-print_format', 'json', '-show_streams', '-show_format', file];
}

// "ffmpeg version 9.0-full_build-www.gyan.dev Copyright ..." -> "9.0-full_build-www.gyan.dev"
export function parseFfmpegVersion(text) {
  const match = /^ffmpeg version (\S+)/m.exec(String(text ?? ''));
  return match ? match[1] : null;
}

function ratio(text) {
  const match = /^(\d+)\/(\d+)$/.exec(String(text ?? ''));
  if (!match || Number(match[2]) === 0) return null;
  return Number(match[1]) / Number(match[2]);
}

// Summarizes ffprobe JSON. ffprobe output is untrusted process output: every
// field is read defensively and missing values become null.
export function parseProbe(text) {
  const data = JSON.parse(text);
  const streams = Array.isArray(data.streams) ? data.streams : [];
  const video = streams.filter(stream => stream.codec_type === 'video');
  const audio = streams.filter(stream => stream.codec_type === 'audio');
  const v = video[0];
  const a = audio[0];
  const duration = Number(data.format?.duration);
  return {
    videoStreams: video.length,
    audioStreams: audio.length,
    video: v ? {
      codec: v.codec_name ?? null,
      profile: v.profile ?? null,
      width: v.width ?? null,
      height: v.height ?? null,
      pixFmt: v.pix_fmt ?? null,
      rFrameRate: ratio(v.r_frame_rate),
      avgFrameRate: ratio(v.avg_frame_rate),
      frames: v.nb_frames !== undefined ? Number(v.nb_frames) : null,
      colorSpace: v.color_space ?? null,
      colorPrimaries: v.color_primaries ?? null,
      colorTransfer: v.color_transfer ?? null,
      colorRange: v.color_range ?? null,
    } : null,
    audio: a ? {
      codec: a.codec_name ?? null,
      profile: a.profile ?? null,
      sampleRate: a.sample_rate !== undefined ? Number(a.sample_rate) : null,
      channels: a.channels ?? null,
      durationSeconds: Number.isFinite(Number(a.duration ?? NaN)) ? Number(a.duration) : null,
    } : null,
    durationSeconds: Number.isFinite(duration) ? duration : null,
  };
}

// The checks the API applies to the partial (docs/index.html#animacao-render-input):
// H.264, profile size, constant 30 fps, frame count, duration within 0.05 s,
// BT.709 tags, AAC 48 kHz stereo only when the input has audio. Returns the list
// of mismatches ([] when the file passes). `mixed`: the audio is the API's mix, as long as the document, so the track
// has to end with the last frame; a v1 narration may end before it.
export function probeMismatches(probe, { width, height, frames, hasAudio, mixed = false }) {
  const problems = [];
  const expect = (label, actual, expected) => {
    if (actual !== expected) problems.push(label + ': esperado ' + JSON.stringify(expected) + ', obtido ' + JSON.stringify(actual));
  };
  expect('streams de vídeo', probe.videoStreams, 1);
  const v = probe.video;
  if (v) {
    expect('codec de vídeo', v.codec, 'h264');
    expect('largura', v.width, width);
    expect('altura', v.height, height);
    expect('pix_fmt', v.pixFmt, 'yuv420p');
    if (v.rFrameRate === null || Math.abs(v.rFrameRate - FPS) > 1e-6 || v.avgFrameRate === null || Math.abs(v.avgFrameRate - FPS) > 1e-6) {
      problems.push('fps: esperado 30 constante, obtido r=' + v.rFrameRate + ' avg=' + v.avgFrameRate);
    }
    expect('quadros', v.frames, frames);
    expect('color_space', v.colorSpace, 'bt709');
    expect('color_primaries', v.colorPrimaries, 'bt709');
    expect('color_transfer', v.colorTransfer, 'bt709');
    expect('color_range', v.colorRange, 'tv');
  }
  const duration = frames / FPS;
  if (probe.durationSeconds === null || Math.abs(probe.durationSeconds - duration) > 0.05) {
    problems.push('duração: esperado ' + duration.toFixed(3) + ' s ± 0,05, obtido ' + probe.durationSeconds);
  }
  if (hasAudio) {
    expect('streams de áudio', probe.audioStreams, 1);
    if (probe.audio) {
      expect('codec de áudio', probe.audio.codec, 'aac');
      expect('perfil de áudio', probe.audio.profile, 'LC');
      expect('taxa de amostragem', probe.audio.sampleRate, 48000);
      expect('canais', probe.audio.channels, 2);
      if (mixed && (probe.audio.durationSeconds === null || Math.abs(probe.audio.durationSeconds - duration) > 0.05)) {
        problems.push('duração do som: esperado ' + duration.toFixed(3) + ' s ± 0,05, obtido ' + probe.audio.durationSeconds);
      }
    }
  } else {
    expect('streams de áudio', probe.audioStreams, 0);
  }
  return problems;
}
