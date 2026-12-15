// Generates the PLACEHOLDER B-roll of the F5 examples with FFmpeg only: gradients with flat translucent stripes
// (no fine texture: translucent text shadows over fine texture differ by one level with the seek history in
// headless-shell, which would make the golden determinism check depend on the picture) and the text "PLACEHOLDER". They are NOT licensed footage and carry no real content; they exist so the
// examples and the golden frames have a B-roll that cannot be mistaken for the real thing.
//
//   node examples/assets/make-placeholders.mjs                 writes placeholder-*.jpg next to this file
//   node examples/assets/make-placeholders.mjs --video <dir>   writes ONLY placeholder-video.mp4 into <dir> (leaves the committed images alone)
//
// The video is never committed (*.mp4 is git-ignored); the golden harness builds it in a temp folder.
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const fontDir = resolve(here, '..', '..', '..', 'skills', 'clipforge-vertical-ad', 'brands', 'pixel', 'fonts');
const FONT = 'Exo2-VF.ttf';

const IMAGES = [
  { file: 'placeholder-city.jpg', c0: '0x1b2a49', c1: '0x3a0ca3', label: 'CIDADE' },
  { file: 'placeholder-lab.jpg', c0: '0x0f4c5c', c1: '0xe36414', label: 'LABORATORIO' },
  { file: 'placeholder-ocean.jpg', c0: '0x2b2d42', c1: '0xef233c', label: 'OCEANO' },
];

// drawtext runs with the font folder as cwd so the filter needs no drive letter (the colon breaks the filter syntax).
function text(label, y, size) {
  return `drawtext=fontfile=${FONT}:text='${label}':fontcolor=white:fontsize=${size}:x=(w-text_w)/2:y=${y}:box=1:boxcolor=black@0.55:boxborderw=24`;
}

// Flat translucent stripes: enough shape to see the Ken Burns move, nothing fine.
const STRIPES = [0, 1, 2, 3, 4, 5].map(i => `drawbox=x=${i * 180}:y=0:w=90:h=ih:color=white@0.10:t=fill`).join(',')
  + ',drawbox=x=0:y=300:w=iw:h=120:color=black@0.12:t=fill,drawbox=x=0:y=1100:w=iw:h=200:color=white@0.08:t=fill';

function run(args) {
  execFileSync('ffmpeg', ['-hide_banner', '-nostdin', '-v', 'error', '-y', ...args], { cwd: fontDir, stdio: 'inherit' });
}

const videoAt = process.argv.indexOf('--video');
for (const image of videoAt === -1 ? IMAGES : []) {
  run([
    '-f', 'lavfi', '-i', `gradients=s=1080x1920:c0=${image.c0}:c1=${image.c1}:x0=0:y0=0:x1=1080:y1=1920:d=1:r=1`,
    '-vf', `${STRIPES},${text('PLACEHOLDER', '1640', 90)},${text(image.label, '1760', 64)}`,
    '-frames:v', '1', '-q:v', '5', join(here, image.file),
  ]);
}

if (videoAt !== -1) {
  const dir = resolve(process.argv[videoAt + 1]);
  mkdirSync(dir, { recursive: true });
  // 4 s at 30 fps, 540 × 960: small, and the moving test pattern proves the frame changes with the frame.
  run(['-f', 'lavfi', '-i', 'testsrc2=s=540x960:d=4:r=30', '-vf', `${text('PLACEHOLDER VIDEO', '800', 40)}`, '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', join(dir, 'placeholder-video.mp4')]);
}
