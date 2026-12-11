// Prints Markdown tables from the latest.json of each benchmark command, to
// paste into references/render-results.md after a rerun. Read-only.
//
//   node summarize.mjs [capture|legibility|workers|workers-software|encode|stability ...]
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { artifactsDir } from './lib/config.mjs';

const load = name => {
  const file = path.join(artifactsDir(), name, 'latest.json');
  return existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : null;
};
const row = cells => '| ' + cells.map(cell => (cell === null || cell === undefined ? '—' : String(cell))).join(' | ') + ' |';
const table = (head, rows) => [row(head), row(head.map(() => '---')), ...rows.map(row)].join('\n');

const sections = {
  capture(name = 'capture') {
    const data = load(name);
    if (!data) return '';
    const rows = [];
    for (const result of data.results) {
      if (result.error) { rows.push([result.scene, result.method, 'erro', result.error.split('\n')[0]]); continue; }
      for (const config of result.configs) {
        rows.push([result.scene, result.method, config.format + (config.optimizeForSpeed ? ' opt' : ''), config.seekMs.mean, config.captureMs.mean, config.captureMs.p95, config.totalMs.mean, config.fpsSingle, Math.round(config.meanBytes / 1024)]);
      }
      rows.push([result.scene, result.method, 'draft 720 jpeg92 opt', '', '', result.draft.totalMs.p95, result.draft.totalMs.mean, result.draft.fpsSingle, result.draft.size ? result.draft.size.width + 'x' + result.draft.size.height : '']);
    }
    const extra = data.results.filter(result => !result.error).map(result => `- ${result.scene}/${result.method}: warm-up ${result.warmupMs} ms (${result.warmupPumps} beginFrame noDisplayUpdates), determinismo ${result.determinism.identical ? 'idêntico' : 'DIFERENTE'}, requisições bloqueadas ${result.blockedRequests}`);
    return '### ' + name + ' (' + data.recordedAt + ', flags ' + data.plan.flags + ', ' + data.plan.framesPerConfig + ' quadros por config)\n\n'
      + table(['cena', 'método', 'formato', 'seek ms', 'captura ms', 'captura p95', 'total ms', 'fps (1 worker)', 'KiB/quadro'], rows) + '\n\n' + extra.join('\n');
  },
  legibility() {
    const data = load('legibility');
    if (!data) return '';
    return '### legibility (' + data.recordedAt + ', ' + data.comparisons + ' comparações, ' + data.errors + ' erros)\n\n'
      + table(['cena formato opt espaço', 'SSIM quadro inteiro', 'SSIM texto (média)', 'SSIM texto (pior)'], data.table.map(entry => [entry.key, entry.fullMean, entry.textMean, entry.textMin]))
      + '\n\nPiores recortes:\n\n' + table(['cena', 'quadro', 'formato', 'opt', 'recorte', 'espaço', 'SSIM', 'Y', 'U', 'V'], data.worst.map(w => [w.scene, w.frame, w.format, w.opt, w.region, w.space, w.ssim, w.y, w.u, w.v]));
  },
  workers(name = 'workers') {
    const data = load(name);
    if (!data) return '';
    const rows = data.results.map(result => [result.scene, result.count, result.aggregate?.summedFps ?? result.error, result.aggregate ? Math.round(result.aggregate.wallMs / 1000) : null,
      result.perWorker ? Math.round(result.perWorker.reduce((sum, worker) => sum + worker.captureMs, 0) / result.perWorker.length) : null,
      result.cpuPercent, result.systemUsedPeakMB, result.resources?.chromeWorkingSetMaxMB, result.resources?.gpu?.['rx.3D']?.mean, result.resources?.gpu?.['rx.3D']?.max,
      result.resources?.gpu?.['rx.vramMaxMB'], result.resources?.gpu?.['igpu.3D']?.max ?? 0, result.failures?.length ? result.failures.join('; ').slice(0, 120) : '']);
    return '### ' + name + ' (' + data.recordedAt + ', ' + JSON.stringify(data.plan) + ')\n\n'
      + table(['cena', 'workers', 'fps somados', 'parede s', 'captura ms/quadro (média)', 'CPU %', 'RAM sistema pico MB', 'headless-shell WS pico MB', 'RX 3D % média', 'RX 3D % pico', 'RX VRAM pico MB', 'iGPU 3D % pico', 'falhas'], rows);
  },
  'workers-software'() { return this.workers('workers-software'); },
  encode() {
    const data = load('encode');
    if (!data) return '';
    return data.results.map(result => '### encode ' + result.scene + ' (' + data.recordedAt + ', ' + result.frames + ' quadros; carga: ' + result.load.workers + ' workers a ' + result.load.captureFps + ' fps, CPU ' + result.load.cpuPercent + '%, RX Video Codec pico ' + (result.load.resources?.gpu?.['rx.VideoCodec']?.max ?? '—') + '%)\n\n'
      + table(['encoder', 'Mbps', 'fps ocioso', 'fps com workers', 'SSIM', 'PSNR dB', 'VMAF'], result.encoders.map(encoder => [encoder.id, encoder.idle.mbps, encoder.idle.fps, encoder.underLoad?.fps, encoder.quality?.ssim, encoder.quality?.psnr, encoder.quality?.vmaf]))).join('\n\n');
  },
  stability() {
    const data = load('stability');
    if (!data) return '';
    return '### stability (' + data.recordedAt + ', ' + JSON.stringify(data.plan) + ')\n\n'
      + '- fps somados: ' + data.aggregate?.summedFps + ', quadros: ' + data.aggregate?.frames + ', parede: ' + Math.round((data.aggregate?.wallMs ?? 0) / 1000) + ' s, CPU ' + data.cpuPercent + '%\n'
      + '- travamento: ' + (data.hang ? JSON.stringify(data.hang) : 'nenhum') + '; falhas: ' + (data.failures?.length ? data.failures.join('; ') : 'nenhuma') + '\n'
      + '- chunks verificados: ' + JSON.stringify(data.verifiedChunks?.map(chunk => ({ file: chunk.file, mbps: chunk.bitRate ? Math.round(chunk.bitRate / 1e5) / 10 : null, duration: chunk.duration, errors: chunk.decodeErrors || 'nenhum' }))) + '\n'
      + '- eventos do sistema: ' + JSON.stringify(data.systemEvents) + '\n\n'
      + table(['minuto', 'RX 3D %', 'RX Video Codec %', 'headless-shell WS MB', 'RAM livre mín MB'], (data.minuteBuckets ?? []).map(bucket => [bucket.minute, bucket.rx3d, bucket.rxEncode, bucket.chromeMB, bucket.availableMinMB]));
  },
};

const wanted = process.argv.slice(2);
for (const name of wanted.length ? wanted : Object.keys(sections)) {
  const text = name.startsWith('capture-') ? sections.capture(name) : sections[name]?.call(sections);
  if (text) console.log(text + '\n');
}
