// Parsers for FFmpeg's ssim/psnr/libvmaf summaries and progress lines.
// FFmpeg output is untrusted process output (AGENTS.md): a summary that is not
// found is an error, never a default value, so a broken run cannot pass as a
// perfect score.

const NUMBER = '(-?[0-9.]+|inf)';

function toNumber(text) {
  return text === 'inf' ? Infinity : Number(text);
}

// "[Parsed_ssim_4 @ 0x..] SSIM Y:0.995 (23.4) U:0.998 (27.1) V:0.997 (26.0) All:0.996 (24.1)"
// Plane names depend on the pixel format (Y/U/V, R/G/B), so keys are kept as reported.
export function parseSsim(stderr) {
  const lines = String(stderr).split(/\r?\n/).filter(line => /\bSSIM\b.*All:/.test(line));
  if (lines.length === 0) throw new Error('Resumo do SSIM não encontrado na saída do FFmpeg.');
  const line = lines[lines.length - 1];
  const result = {};
  for (const match of line.matchAll(new RegExp('([A-Za-z]+):' + NUMBER + '(?: \\(' + NUMBER + '\\))?', 'g'))) {
    result[match[1]] = toNumber(match[2]);
    if (match[1] === 'All' && match[3] !== undefined) result.db = toNumber(match[3]);
  }
  if (!Number.isFinite(result.All)) throw new Error('SSIM sem valor "All": ' + line);
  return result;
}

// "[Parsed_psnr_0 @ ..] PSNR y:45.1 u:48.2 v:48.1 average:46.0 min:44.1 max:48.0"
export function parsePsnr(stderr) {
  const lines = String(stderr).split(/\r?\n/).filter(line => /\bPSNR\b.*average:/.test(line));
  if (lines.length === 0) throw new Error('Resumo do PSNR não encontrado na saída do FFmpeg.');
  const line = lines[lines.length - 1];
  const result = {};
  for (const match of line.matchAll(new RegExp('([A-Za-z]+):' + NUMBER, 'g'))) result[match[1]] = toNumber(match[2]);
  if (result.average === undefined) throw new Error('PSNR sem média: ' + line);
  return result;
}

// "[Parsed_libvmaf_2 @ ..] VMAF score: 96.123456"
export function parseVmaf(stderr) {
  const matches = [...String(stderr).matchAll(/VMAF score[:=]\s*([0-9.]+)/g)];
  if (matches.length === 0) throw new Error('Resultado do VMAF não encontrado na saída do FFmpeg.');
  return Number(matches[matches.length - 1][1]);
}

// "-progress pipe:1" blocks: key=value lines ending in "progress=continue|end".
export function parseProgressBlocks(text) {
  const blocks = [];
  let current = {};
  for (const line of String(text).split(/\r?\n/)) {
    const index = line.indexOf('=');
    if (index <= 0) continue;
    const key = line.slice(0, index).trim();
    const value = line.slice(index + 1).trim();
    current[key] = value;
    if (key === 'progress') {
      blocks.push({
        frame: current.frame !== undefined ? Number(current.frame) : null,
        fps: current.fps !== undefined ? Number(current.fps) : null,
        outTimeUs: current.out_time_us !== undefined ? Number(current.out_time_us) : null,
        speed: current.speed ? Number(String(current.speed).replace('x', '')) : null,
        done: value === 'end',
      });
      current = {};
    }
  }
  return blocks;
}

// Bitrate in bits per second from ffprobe "-show_entries format=bit_rate,duration,size".
export function parseProbeFormat(json) {
  const format = JSON.parse(json).format ?? {};
  const duration = Number(format.duration);
  const size = Number(format.size);
  if (!Number.isFinite(duration) || duration <= 0 || !Number.isFinite(size)) throw new Error('ffprobe sem duração ou tamanho válidos.');
  return { duration, size, bitRate: Number(format.bit_rate) || Math.round((size * 8) / duration) };
}
