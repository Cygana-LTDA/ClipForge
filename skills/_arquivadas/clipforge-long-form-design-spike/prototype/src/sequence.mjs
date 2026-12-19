export const FRAME_RATE = 24;
export const SCENE_DURATION = 5;
export const durations = [5, 15, 30];

const labels = ['Abertura', 'Contexto', 'Demonstração', 'Depoimento', 'Conclusão'];

export const assets = [
  { id: 'studio', label: 'Estúdio', proxyStart: 0, color: '#1f4d6e' },
  { id: 'process', label: 'Processo', proxyStart: 5, color: '#775933' },
  { id: 'archive', label: 'Arquivo', proxyStart: 10, color: '#4e416d' },
];

export function sequence(minutes) {
  const duration = minutes * 60;
  const scenes = Array.from({ length: duration / SCENE_DURATION }, (_, index) => {
    const id = index + 1;
    return {
      id,
      chapter: Math.floor(index / 12) + 1,
      label: labels[index % labels.length],
      start: index * SCENE_DURATION,
      end: id * SCENE_DURATION,
      assetId: assets[index % assets.length].id,
    };
  });

  return {
    duration,
    scenes,
    tracks: [
      { id: 'video', label: 'Vídeo', step: SCENE_DURATION, length: SCENE_DURATION },
      { id: 'voice', label: 'Narração', step: SCENE_DURATION, length: 4.5 },
      { id: 'music', label: 'Música', step: 60, length: 60 },
      { id: 'captions', label: 'Legendas', step: 0.5, length: 0.4 },
    ],
  };
}

// The fixtures have evenly spaced items, so the viewport can index straight into
// the fixture without constructing offscreen nodes. Real interval tracks need an index.
export function visibleItems({ step, length }, start, end, duration) {
  const first = Math.max(0, Math.floor((start - length) / step) + 1);
  const last = Math.min(Math.ceil(duration / step), Math.ceil(end / step));
  return Array.from({ length: Math.max(0, last - first) }, (_, offset) => {
    const index = first + offset;
    return { index, start: index * step, end: Math.min(duration, index * step + length) };
  });
}

export function sceneAt(timeline, time) {
  return timeline.scenes[Math.min(Math.floor(time / SCENE_DURATION), timeline.scenes.length - 1)];
}

export function proxyTime(scene, asset, time) {
  // Quantize to one frame to keep the browser seek and FFmpeg fixture on the same clock.
  const frames = Math.floor((time - scene.start) * FRAME_RATE);
  return (asset.proxyStart * FRAME_RATE + Math.min(frames, SCENE_DURATION * FRAME_RATE - 1)) / FRAME_RATE;
}

export function clock(seconds) {
  const minutes = Math.floor(seconds / 60);
  return `${String(minutes).padStart(2, '0')}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
}
