import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { objectMark } from '../../runtime/object-marks.ts';
import { MIN_STROKE } from './draw.ts';

export interface SvgPath {
  /** Path data from `toPathData`; an empty string draws nothing. */
  d: string;
  color: string;
  /** Stroke width in px; below MIN_STROKE the layout lint blocks it, so it is raised here. */
  width: number;
  opacity?: number;
  /** Filled shape (no stroke) instead of a line. */
  fill?: boolean;
  /** Something the caption may pass over, by name (`runtime/object-marks.ts`). */
  object?: string;
}

/**
 * Last child of every full-frame SVG of the diagram elements: an invisible
 * full-frame rect keyed by the ABSOLUTE frame, so React inserts a new element
 * on every frame and Chromium re-rasters the whole frame area.
 *
 * Why (same finding as the map elements' FullFrameSvg): when a frame changes
 * only part of the drawing, Chromium re-rasters just the damaged rect and Skia
 * antialiases the static strokes cut by that rect's edges slightly
 * differently from a full raster, so the pixels of frame N depend on the frame
 * drawn before it. That breaks the golden double-render check (both seek
 * orders must give the same hash, docs/index.html#animacao-pacote). Fill opacity 0
 * paints nothing.
 */
function FrameGuardRect() {
  const { absoluteFrame } = useFrameInfo();
  return <rect key={absoluteFrame} x={0} y={0} width={1080} height={1920} fill="#000" fillOpacity={0} />;
}

/** An empty full-frame SVG with only the guard: a template adds it so HTML-only frames are also fully re-rastered. */
export function FullFrameGuard() {
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }}>
      <FrameGuardRect />
    </svg>
  );
}

/**
 * One full-frame SVG with the given paths. No transform and no dash offset:
 * the geometry already is the frame's drawing state (see path.ts), so seeking
 * in any order paints the same pixels (a CSS-transformed SVG was rasterized
 * differently depending on the previous frame, which broke the double-render
 * hash).
 */
export function StrokeLayer({ paths }: { paths: readonly SvgPath[] }) {
  const visible = paths.filter((p) => p.d !== '');
  if (visible.length === 0) return null;
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }}>
      {visible.map((p, i) =>
        p.fill ? (
          <path key={i} {...(p.object === undefined ? {} : objectMark({ name: p.object }))} d={p.d} fill={p.color} stroke="none" opacity={p.opacity ?? 1} />
        ) : (
          <path
            key={i}
            d={p.d}
            fill="none"
            stroke={p.color}
            strokeWidth={Math.max(MIN_STROKE, p.width)}
            strokeLinecap="round"
            strokeLinejoin="round"
            opacity={p.opacity ?? 1}
          />
        ),
      )}
      <FrameGuardRect />
    </svg>
  );
}
