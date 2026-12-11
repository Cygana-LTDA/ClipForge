// Aggregates gpu-sampler.ps1 JSON lines over a measurement window. Pure.
import { round, summarize } from './stats.mjs';

export function parseSampleLines(text) {
  const samples = [];
  for (const line of String(text).replace(/^﻿/, '').split(/\r?\n/)) {
    const trimmed = line.trim().replace(/^﻿/, '');
    if (!trimmed) continue;
    try {
      samples.push(JSON.parse(trimmed));
    } catch {
      // A line cut by the sampler being stopped mid-write is skipped, not repaired.
    }
  }
  return samples;
}

// `luids` maps a label ("rx", "igpu") to the LUID string "0x00000000_0x00014CE9".
export function summarizeWindow(samples, { fromMs, toMs, luids = {} }) {
  const inside = samples.filter(sample => sample.t >= fromMs && sample.t <= toMs);
  const engineSeries = {};
  for (const [label, luid] of Object.entries(luids)) {
    // Engine names come from the driver: AMD reports the encoder as
    // "Video Codec Engine", not "VideoEncode", so every name seen is kept.
    const names = new Set();
    for (const sample of inside) {
      for (const key of Object.keys(sample.engines ?? {})) {
        const [keyLuid, keyEngine] = key.split('|');
        if (keyLuid.toUpperCase() === luid.toUpperCase()) names.add(normalizeEngine(keyEngine));
      }
    }
    for (const engine of names) {
      const values = inside.map(sample => engineValue(sample.engines ?? {}, luid, engine));
      const stats = summarize(values);
      if (stats.max > 0) engineSeries[label + '.' + engine] = { mean: round(stats.mean, 1), max: round(stats.max, 1) };
    }
    const vram = inside.map(sample => sample.vramBytes?.[luid]).filter(Number.isFinite);
    if (vram.length) engineSeries[label + '.vramMaxMB'] = round(Math.max(...vram) / 1048576, 0);
  }
  const chrome = inside.map(sample => sample.chrome?.workingSet).filter(Number.isFinite);
  const ffmpeg = inside.map(sample => sample.ffmpeg?.workingSet).filter(Number.isFinite);
  const available = inside.map(sample => sample.availableMb).filter(Number.isFinite);
  return {
    samples: inside.length,
    gpu: engineSeries,
    chromeWorkingSetMaxMB: chrome.length ? round(Math.max(...chrome) / 1048576, 0) : null,
    ffmpegWorkingSetMaxMB: ffmpeg.length ? round(Math.max(...ffmpeg) / 1048576, 0) : null,
    availableMinMB: available.length ? Math.min(...available) : null,
  };
}

// Canonical engine labels: "3d" -> "3D", "video codec engine"/"VideoEncode" ->
// "VideoCodec", others lower-cased with spaces removed.
export function normalizeEngine(name) {
  const lower = String(name).toLowerCase();
  if (lower === '3d') return '3D';
  if (lower.includes('video codec') || lower.includes('videoencode')) return 'VideoCodec';
  return lower.replace(/\s+/g, '');
}

// Engine keys are "<LUID>|<engtype>"; casing and names differ across drivers.
function engineValue(engines, luid, engine) {
  let total = 0;
  for (const [key, value] of Object.entries(engines)) {
    const [keyLuid, keyEngine] = key.split('|');
    if (keyLuid.toUpperCase() === luid.toUpperCase() && normalizeEngine(keyEngine) === engine) total += value;
  }
  return Math.min(100, total);
}
