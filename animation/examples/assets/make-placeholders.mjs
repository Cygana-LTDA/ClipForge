// Generates the PLACEHOLDER B-roll of the F5 examples with FFmpeg only: gradients with flat translucent stripes
// (no fine texture: translucent text shadows over fine texture differ by one level with the seek history in
// headless-shell, which would make the golden determinism check depend on the picture) and the text "PLACEHOLDER". They are NOT licensed footage and carry no real content; they exist so the
// examples and the golden frames have a B-roll that cannot be mistaken for the real thing.
//
//   node examples/assets/make-placeholders.mjs                 writes placeholder-*.jpg next to this file
//   node examples/assets/make-placeholders.mjs placeholder-lab.jpg ...   writes only these, and touches no other: another
//                                                              FFmpeg gives other bytes, and the golden frames depend on them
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

// For the horizontal: a lying picture, and an upright one with something from top to bottom (a tower with a light),
// so that a cut shows. Drawn by hand with boxes, as the others.
const box = (x, y, w, h, color) => `drawbox=x=${x}:y=${y}:w=${w}:h=${h}:color=${color}:t=fill`;
const DRAWN = [
  {
    file: 'placeholder-coast.jpg', size: [1920, 1080], c0: '0x0b3954', c1: '0xbfd7ea', label: 'LITORAL', at: [40, 130],
    shapes: [box(0, 700, 1920, 380, '0x08293d'), box(0, 700, 1920, 10, '0xdfe9f0'), box(260, 520, 420, 180, '0x5c3d2e'), box(330, 440, 60, 80, '0x5c3d2e'), box(1180, 600, 560, 100, '0x7a4e2d'), box(1380, 470, 160, 130, '0xf4f1de')],
  },
  {
    file: 'placeholder-tower.jpg', size: [1080, 1620], c0: '0x14213d', c1: '0xf4a261', label: 'TORRE', at: [1380, 1480],
    shapes: [box(0, 1340, 1080, 280, '0x1d1a26'), box(400, 330, 280, 1010, '0xf4f1de'), ...[470, 750, 1030].map((y) => box(400, y, 280, 140, '0xc1121f')), box(360, 290, 360, 40, '0x1d1a26'), box(430, 150, 220, 140, '0xffd166'), box(400, 100, 280, 50, '0xc1121f')],
  },
];

// A figure cut out of its background: what is around it stays transparent, for media.image without a background.
const CUTOUT = {
  file: 'placeholder-cutout.png', size: [600, 720],
  shapes: [box(60, 0, 480, 480, '0xf4f1de'), box(120, 60, 360, 300, '0x14213d'), box(240, 480, 120, 120, '0xf4f1de'), box(120, 600, 360, 120, '0xf4f1de')],
};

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

const names = process.argv.slice(2);
const videoAt = process.argv.indexOf('--video');
const known = [...DRAWN, ...IMAGES, CUTOUT].map(({ file }) => file);
const unknown = videoAt === -1 ? names.filter((name) => !known.includes(name)) : [];
if (unknown.length > 0 || (videoAt !== -1 && names.length !== 2)) {
  console.error(`${unknown.length > 0 ? `não conheço ${unknown.join(', ')}` : '--video pede só a pasta'}. Imagens: ${known.join(', ')}`);
  process.exit(1);
}
const wanted = ({ file }) => videoAt === -1 && (names.length === 0 || names.includes(file));
for (const { file, size: [w, h], c0, c1, label, at, shapes } of DRAWN.filter(wanted)) {
  run([
    '-f', 'lavfi', '-i', `gradients=s=${w}x${h}:c0=${c0}:c1=${c1}:x0=0:y0=0:x1=0:y1=${h}:d=1:r=1`,
    '-vf', `${shapes.join(',')},${text('PLACEHOLDER', String(at[0]), 64)},${text(label, String(at[1]), 48)}`,
    '-frames:v', '1', '-q:v', '5', join(here, file),
  ]);
}
for (const image of IMAGES.filter(wanted)) {
  run([
    '-f', 'lavfi', '-i', `gradients=s=1080x1920:c0=${image.c0}:c1=${image.c1}:x0=0:y0=0:x1=1080:y1=1920:d=1:r=1`,
    '-vf', `${STRIPES},${text('PLACEHOLDER', '1640', 90)},${text(image.label, '1760', 64)}`,
    '-frames:v', '1', '-q:v', '5', join(here, image.file),
  ]);
}

if (wanted(CUTOUT)) {
  const [w, h] = CUTOUT.size;
  // `replace` writes the opacity of the box too; without it the box is painted on nothing and stays invisible.
  run(['-f', 'lavfi', '-i', `color=c=black@0:s=${w}x${h},format=rgba`, '-vf', CUTOUT.shapes.map((shape) => `${shape}:replace=1`).join(','), '-frames:v', '1', join(here, CUTOUT.file)]);
}

if (videoAt !== -1) {
  const dir = resolve(process.argv[videoAt + 1]);
  mkdirSync(dir, { recursive: true });
  // 4 s at 30 fps, 540 × 960: small, and the moving test pattern proves the frame changes with the frame.
  run(['-f', 'lavfi', '-i', 'testsrc2=s=540x960:d=4:r=30', '-vf', `${text('PLACEHOLDER VIDEO', '800', 40)}`, '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', join(dir, 'placeholder-video.mp4')]);
}
