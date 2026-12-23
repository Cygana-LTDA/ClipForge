/**
 * The mascot: a rounded robot head with an antenna, drawn in a 100 × 100
 * viewBox (our own shapes). Strokes are ≥ 4 units, i.e. ≥ 4.8 px at the
 * smallest size (120), above the 3 px lint minimum.
 */

import type { MascotPose } from './manifest.ts';

function Eyes({ pose, blink }: { pose: MascotPose; blink: boolean }) {
  if (blink || pose === 'happy') {
    // Closed or smiling eyes: arcs.
    const d = pose === 'happy' && !blink ? 'M30 50 Q36 43 42 50 M58 50 Q64 43 70 50' : 'M30 49 L42 49 M58 49 L70 49';
    return <path d={d} fill="none" stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" />;
  }
  const r = pose === 'surprised' || pose === 'wow' ? 7.5 : 5.5;
  const dy = pose === 'thinking' ? -3 : 0;
  const dx = pose === 'thinking' ? 3 : 0;
  return (
    <g fill="#FFFFFF">
      <circle cx={36 + dx} cy={48 + dy} r={r} />
      <circle cx={64 + dx} cy={48 + dy} r={r} />
    </g>
  );
}

function Mouth({ pose }: { pose: MascotPose }) {
  switch (pose) {
    case 'happy':
      return <path d="M36 62 Q50 76 64 62" fill="none" stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" />;
    case 'surprised':
      return <ellipse cx={50} cy={67} rx={6} ry={7.5} fill="#FFFFFF" />;
    case 'wow':
      return <path d="M38 62 Q50 80 62 62 Z" fill="#FFFFFF" />;
    case 'thinking':
      return <path d="M42 67 L60 64" fill="none" stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" />;
    case 'sad':
      return <path d="M38 70 Q50 60 62 70" fill="none" stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" />;
    case 'idle':
      return <path d="M40 65 Q50 70 60 65" fill="none" stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" />;
  }
}

/** Antenna of ui.reaction-mascot v1 and of tech-stage.scene v1 and v2 in the poses that call attention. */
export const MASCOT_ALERT_V1 = '#FFD60A';

export function MascotView({ pose, blink, color, alert, thought = '#FFFFFF', size }: { pose: MascotPose; blink: boolean; color: string; alert: string; thought?: string; size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true" style={{ display: 'block', overflow: 'visible' }}>
      <line x1={50} y1={20} x2={50} y2={8} stroke={color} strokeWidth={4} strokeLinecap="round" />
      <circle cx={50} cy={7} r={5} fill={pose === 'wow' || pose === 'surprised' ? alert : color} />
      <rect x={10} y={20} width={80} height={72} rx={22} fill={color} />
      <rect x={18} y={30} width={64} height={52} rx={16} fill="#101010" />
      <Eyes pose={pose} blink={blink} />
      <Mouth pose={pose} />
      {/* The face is on its own dark screen; the two dots of a thought are on the ground. */}
      {pose === 'thinking' && (
        <g fill={thought}>
          <circle cx={92} cy={18} r={3.5} />
          <circle cx={99} cy={8} r={5} />
        </g>
      )}
    </svg>
  );
}
