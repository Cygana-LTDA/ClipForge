// Minimal PNG decoder for the lint profile: the captures Chromium returns are
// 8-bit, non-interlaced RGB or RGBA (color types 2 and 6). Anything else is
// refused instead of guessed: a wrong decode would make the contrast and flash
// rules read wrong pixels without failing. The overlay profile uses it too, to
// give an alpha channel back to a frame that came without one.
import { crc32, deflateSync, inflateSync } from 'node:zlib';

const SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const CHANNELS = { 2: 3, 6: 4 };

// Undoes the filter of one row in place. `up` is the row above, all zeros for the first one. One loop per filter: the lint
// decodes every frame of the video, and choosing the filter per byte took as long as the capture.
function unfilter(filter, row, up, channels, y) {
  const { length } = row;
  switch (filter) {
    case 0: return;
    case 1:
      for (let x = channels; x < length; x++) row[x] += row[x - channels];
      return;
    case 2:
      for (let x = 0; x < length; x++) row[x] += up[x];
      return;
    case 3:
      for (let x = 0; x < channels; x++) row[x] += up[x] >> 1;
      for (let x = channels; x < length; x++) row[x] += (row[x - channels] + up[x]) >> 1;
      return;
    case 4:
      // Paeth with nothing to the left picks the byte above.
      for (let x = 0; x < channels; x++) row[x] += up[x];
      for (let x = channels; x < length; x++) {
        const a = row[x - channels];
        const b = up[x];
        const c = up[x - channels];
        let pa = b - c;
        let pb = a - c;
        let pc = pa + pb;
        if (pa < 0) pa = -pa;
        if (pb < 0) pb = -pb;
        if (pc < 0) pc = -pc;
        row[x] += pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      }
      return;
    default: throw new Error('PNG com filtro desconhecido ' + filter + ' na linha ' + y);
  }
}

// Returns { width, height, channels, data: Uint8Array } (rows top to bottom).
export function decodePng(buffer) {
  if (buffer.length < 33 || !buffer.subarray(0, 8).equals(SIGNATURE)) throw new Error('PNG inválido: assinatura ausente');
  let offset = 8;
  let header = null;
  const idat = [];
  while (offset + 8 <= buffer.length) {
    const length = buffer.readUInt32BE(offset);
    const type = buffer.toString('latin1', offset + 4, offset + 8);
    const start = offset + 8;
    if (start + length + 4 > buffer.length) throw new Error('PNG truncado no bloco ' + type);
    const chunk = buffer.subarray(start, start + length);
    if (type === 'IHDR') {
      header = {
        width: chunk.readUInt32BE(0), height: chunk.readUInt32BE(4), bitDepth: chunk[8], colorType: chunk[9], interlace: chunk[12],
      };
    } else if (type === 'IDAT') {
      idat.push(chunk);
    } else if (type === 'IEND') {
      break;
    }
    offset = start + length + 4; // skip CRC
  }
  if (!header) throw new Error('PNG sem IHDR');
  const channels = CHANNELS[header.colorType];
  if (header.bitDepth !== 8 || !channels || header.interlace !== 0) {
    throw new Error('PNG não suportado (profundidade ' + header.bitDepth + ', tipo de cor ' + header.colorType + ', entrelaçado ' + header.interlace + ')');
  }
  const { width, height } = header;
  const raw = inflateSync(Buffer.concat(idat));
  const stride = width * channels;
  if (raw.length < height * (stride + 1)) throw new Error('PNG com dados de imagem incompletos');
  const data = new Uint8Array(height * stride);
  let up = new Uint8Array(stride);
  for (let y = 0; y < height; y++) {
    const source = y * (stride + 1);
    const row = data.subarray(y * stride, (y + 1) * stride);
    row.set(raw.subarray(source + 1, source + 1 + stride));
    unfilter(raw[source], row, up, channels, y);
    up = row;
  }
  return { width, height, channels, data };
}

function chunkOf(type, content) {
  const body = Buffer.concat([Buffer.from(type, 'latin1'), content]);
  const out = Buffer.alloc(body.length + 8);
  out.writeUInt32BE(content.length, 0);
  body.copy(out, 4);
  out.writeUInt32BE(crc32(body), body.length + 4);
  return out;
}

// The same picture as 8-bit RGBA with every pixel opaque. Chromium drops the
// alpha channel of a capture whose pixels are all opaque (a transition between
// two full-frame scenes), and the overlay MOV has one pixel format for all its
// frames. The colour chunks are copied, so FFmpeg reads the same colour in it as
// in the frames around it. `tRNS` would mean transparency in an RGB file: refused.
export function opaqueToRgba(buffer) {
  const { width, height, channels, data } = decodePng(buffer);
  if (channels !== 3) throw new Error('PNG já tem canal alpha');
  const before = [];
  for (let offset = 8; offset + 8 <= buffer.length;) {
    const end = offset + 12 + buffer.readUInt32BE(offset);
    const type = buffer.toString('latin1', offset + 4, offset + 8);
    if (type === 'tRNS') throw new Error('PNG RGB com cor transparente (tRNS)');
    if (type === 'IDAT') break;
    if (type !== 'IHDR') before.push(buffer.subarray(offset, end));
    offset = end;
  }
  const header = Buffer.from(buffer.subarray(16, 29));
  header[9] = 6;
  // Filter 2 (difference from the row above) in every row.
  const stride = width * 4;
  const raw = Buffer.alloc(height * (stride + 1));
  for (let y = 0; y < height; y++) {
    const row = y * (stride + 1);
    raw[row] = 2;
    for (let x = 0; x < width; x++) {
      const from = (y * width + x) * 3;
      const to = row + 1 + x * 4;
      for (let c = 0; c < 3; c++) raw[to + c] = data[from + c] - (y > 0 ? data[from + c - width * 3] : 0);
      raw[to + 3] = y > 0 ? 0 : 255;
    }
  }
  return Buffer.concat([SIGNATURE, chunkOf('IHDR', header), ...before, chunkOf('IDAT', deflateSync(raw, { level: 3 })), chunkOf('IEND', Buffer.alloc(0))]);
}
