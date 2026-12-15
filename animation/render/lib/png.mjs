// Minimal PNG decoder for the lint profile: the captures Chromium returns are
// 8-bit, non-interlaced RGB or RGBA (color types 2 and 6). Anything else is
// refused instead of guessed: a wrong decode would make the contrast and flash
// rules read wrong pixels without failing.
import { inflateSync } from 'node:zlib';

const SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const CHANNELS = { 2: 3, 6: 4 };

function paeth(a, b, c) {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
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
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    const source = y * (stride + 1) + 1;
    const row = y * stride;
    const previous = row - stride;
    for (let x = 0; x < stride; x++) {
      const value = raw[source + x];
      const left = x >= channels ? data[row + x - channels] : 0;
      const up = y > 0 ? data[previous + x] : 0;
      const upLeft = y > 0 && x >= channels ? data[previous + x - channels] : 0;
      switch (filter) {
        case 0: data[row + x] = value; break;
        case 1: data[row + x] = (value + left) & 0xff; break;
        case 2: data[row + x] = (value + up) & 0xff; break;
        case 3: data[row + x] = (value + ((left + up) >> 1)) & 0xff; break;
        case 4: data[row + x] = (value + paeth(left, up, upLeft)) & 0xff; break;
        default: throw new Error('PNG com filtro desconhecido ' + filter + ' na linha ' + y);
      }
    }
  }
  return { width, height, channels, data };
}
