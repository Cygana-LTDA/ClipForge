import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  COLOR_FILTER, COLOR_TAGS, audioArgs, audioTrack, chunkEncodeArgs, codecArgs, concatArgs, concatList, encoderProbeArgs, formatSeconds,
  muxArgs, parseFfmpegVersion, parseProbe, probeMismatches,
} from '../../lib/ffmpeg.mjs';

const valueAfter = (args, flag) => args[args.indexOf(flag) + 1];

test('perfis de vídeo idênticos ao contrato', () => {
  assert.equal(codecArgs('draft', 'h264_amf').join(' '), '-c:v h264_amf -usage transcoding -quality quality -rc vbr_peak -b:v 14M -maxrate 16M -bufsize 16M -profile:v high -g 30');
  assert.equal(codecArgs('draft', 'libx264').join(' '), '-c:v libx264 -preset veryfast -crf 23 -profile:v high -g 30 -keyint_min 30 -sc_threshold 0');
  assert.equal(codecArgs('delivery', 'h264_amf').join(' '), '-c:v h264_amf -usage transcoding -quality quality -rc vbr_peak -b:v 14M -maxrate 16M -bufsize 32M -profile:v high -g 30');
  assert.equal(codecArgs('delivery', 'libx264').join(' '), '-c:v libx264 -preset slow -crf 18 -profile:v high -maxrate 16M -bufsize 32M -g 30 -keyint_min 30 -sc_threshold 0 -bf 2');
  assert.throws(() => codecArgs('frame', 'libx264'));
  assert.throws(() => codecArgs('draft', 'hevc_amf'));
});

test('conversão e tags BT.709 com setparams (FFmpeg 9)', () => {
  assert.equal(COLOR_FILTER, 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv');
  assert.deepEqual(COLOR_TAGS, ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']);
});

for (const profile of ['draft', 'delivery']) {
  for (const encoder of ['h264_amf', 'libx264']) {
    test('chunk ' + profile + '/' + encoder + ': image2pipe MJPEG a 30 fps, BT.709, sem áudio', () => {
      const args = chunkEncodeArgs({ profile, encoder, imageFormat: 'jpeg', output: 'C:/w/chunks/chunk-0000.mp4' });
      assert.equal(args.slice(args.indexOf('-f'), args.indexOf('-i') + 2).join(' '), '-f image2pipe -framerate 30 -c:v mjpeg -i pipe:0');
      assert.equal(valueAfter(args, '-vf'), COLOR_FILTER);
      assert.equal(valueAfter(args, '-c:v', 2), 'mjpeg');
      assert.ok(args.join(' ').includes(codecArgs(profile, encoder).join(' ')));
      assert.ok(args.join(' ').includes(COLOR_TAGS.join(' ')));
      assert.equal(valueAfter(args, '-pix_fmt'), 'yuv420p');
      assert.ok(args.includes('-an'));
      assert.ok(args.includes('-nostdin'));
      assert.ok(!args.includes('+faststart'), 'faststart só na saída final');
      assert.equal(args.at(-1), 'C:/w/chunks/chunk-0000.mp4');
    });
  }
}

test('chunk de PNG usa o decodificador png', () => {
  const args = chunkEncodeArgs({ profile: 'draft', encoder: 'libx264', imageFormat: 'png', output: 'x.mp4' });
  assert.equal(args[args.indexOf('-i') - 1], 'png');
});

test('sondagem do encoder usa o tamanho do perfil e as opções reais', () => {
  const args = encoderProbeArgs({ profile: 'draft', encoder: 'h264_amf', width: 720, height: 1280 });
  assert.match(valueAfter(args, '-i'), /^color=c=black:s=720x1280:r=30/);
  assert.ok(args.join(' ').includes(codecArgs('draft', 'h264_amf').join(' ')));
  assert.deepEqual(args.slice(-3), ['-f', 'null', '-']);
});

test('lista de concat relativa e só com nomes seguros', () => {
  assert.equal(concatList(['chunk-0000.mp4', 'chunk-0001.mp4']), "file 'chunk-0000.mp4'\nfile 'chunk-0001.mp4'\n");
  assert.throws(() => concatList(["a'b.mp4"]));
  assert.throws(() => concatList(['../x.mp4']));
});

test('concat por cópia; faststart só quando é a saída final', () => {
  const final = concatArgs({ list: 'l.txt', output: 'p.mp4', faststart: true });
  assert.equal(final.slice(final.indexOf('-f'), final.indexOf('-i') + 2).join(' '), '-f concat -safe 0 -i l.txt');
  assert.equal(valueAfter(final, '-c'), 'copy');
  assert.equal(valueAfter(final, '-movflags'), '+faststart');
  assert.ok(!concatArgs({ list: 'l.txt', output: 'v.mp4', faststart: false }).includes('-movflags'));
});

test('mux: áudio do quadro 0 cortado na duração, AAC 48 kHz estéreo por perfil', () => {
  const args = muxArgs({ video: 'v.mp4', audio: 'mix.wav', durationSeconds: 9, profile: 'delivery', output: 'p.mp4' });
  assert.equal(args.slice(args.indexOf('-t'), args.indexOf('-t') + 4).join(' '), '-t 9 -i mix.wav');
  assert.equal(valueAfter(args, '-profile:a'), 'aac_low');
  assert.equal(valueAfter(args, '-c:v'), 'copy');
  assert.equal(valueAfter(args, '-b:a'), '320k');
  assert.equal(valueAfter(args, '-ar'), '48000');
  assert.equal(valueAfter(args, '-ac'), '2');
  assert.equal(valueAfter(args, '-movflags'), '+faststart');
  assert.equal(valueAfter(audioArgs('draft'), '-b:a'), '128k');
  assert.equal(formatSeconds(270 / 30), '9');
  assert.equal(formatSeconds(271 / 30), '9.033333');
});

test('a faixa de áudio é o mix da v2 ou a narração da v1', () => {
  const mix = { path: 'C:/a/mix.wav', sha256: 'a'.repeat(64), durationSeconds: 9 };
  const narration = { path: 'C:/a/n.wav', sha256: 'b'.repeat(64), durationSeconds: 9 };
  assert.equal(audioTrack({ mix }), mix);
  assert.equal(audioTrack({ narration }), narration);
  assert.equal(audioTrack(null), null);
});

test('versão do FFmpeg', () => {
  assert.equal(parseFfmpegVersion('ffmpeg version 9.0-full_build-www.gyan.dev Copyright (c) 2000-2026'), '9.0-full_build-www.gyan.dev');
  assert.equal(parseFfmpegVersion('nada'), null);
});

const PROBE = {
  streams: [
    { codec_type: 'video', codec_name: 'h264', profile: 'High', width: 1080, height: 1920, pix_fmt: 'yuv420p', r_frame_rate: '30/1', avg_frame_rate: '30/1', nb_frames: '270', color_space: 'bt709', color_primaries: 'bt709', color_transfer: 'bt709', color_range: 'tv' },
    { codec_type: 'audio', codec_name: 'aac', profile: 'LC', sample_rate: '48000', channels: 2 },
  ],
  format: { duration: '9.000000' },
};

test('probe aprovado com narração', () => {
  const probe = parseProbe(JSON.stringify(PROBE));
  assert.equal(probe.video.frames, 270);
  assert.deepEqual(probeMismatches(probe, { width: 1080, height: 1920, frames: 270, hasAudio: true }), []);
});

test('probe reprova tamanho, fps variável, tags e áudio inesperado', () => {
  const bad = structuredClone(PROBE);
  bad.streams[0].width = 720;
  bad.streams[0].avg_frame_rate = '2997/100';
  bad.streams[0].color_primaries = 'unknown';
  bad.format.duration = '9.2';
  const problems = probeMismatches(parseProbe(JSON.stringify(bad)), { width: 1080, height: 1920, frames: 270, hasAudio: false });
  const text = problems.join('\n');
  for (const part of ['largura', 'fps', 'color_primaries', 'duração', 'streams de áudio']) assert.ok(text.includes(part), part + ' em ' + text);
});

test('probe sem vídeo ou JSON incompleto não quebra o parser', () => {
  const probe = parseProbe(JSON.stringify({ streams: [], format: {} }));
  assert.equal(probe.video, null);
  assert.ok(probeMismatches(probe, { width: 720, height: 1280, frames: 30, hasAudio: false }).length >= 2);
  assert.throws(() => parseProbe('not json'));
});

// Overlay (render-input v3): PNG captures packed into a MOV by stream copy, never re-encoded.
test('overlay: empacota os PNG por cópia e confere RGBA no probe', async () => {
  const { packOverlayArgs, overlayFrameName, overlayProbeMismatches } = await import('../../lib/ffmpeg.mjs');
  const args = packOverlayArgs({ framesDir: 'C:\\work\\chunks\\frames\\', output: 'C:\\work\\partial.mov' });
  assert.equal(valueAfter(args, '-i'), 'C:\\work\\chunks\\frames/%06d.png');
  assert.equal(valueAfter(args, '-c:v', ), 'png');
  assert.equal(args.at(-1), 'C:\\work\\partial.mov');
  assert.ok(args.join(' ').includes('-map 0:v:0 -c:v copy -an -f mov'));
  assert.equal(overlayFrameName(7), '000007.png');
  const good = { videoStreams: 1, audioStreams: 0, durationSeconds: 3, video: { codec: 'png', width: 1080, height: 1920, pixFmt: 'rgba', rFrameRate: 30, avgFrameRate: 30, frames: 90 } };
  assert.deepEqual(overlayProbeMismatches(good, { frames: 90 }), []);
  const flat = { ...good, audioStreams: 1, video: { ...good.video, pixFmt: 'rgb24', frames: 89 } };
  const problems = overlayProbeMismatches(flat, { frames: 90 }).join(' | ');
  assert.match(problems, /pix_fmt/);
  assert.match(problems, /quadros/);
  assert.match(problems, /áudio/);
});
