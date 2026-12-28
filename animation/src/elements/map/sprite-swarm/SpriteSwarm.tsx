import { useMemo } from 'react';
import type { GeoProjection } from 'd3-geo';
import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { cubic, easeOut } from '../../../time/easing.ts';
import { countryFeature } from '../geo/atlas.ts';
import { mainland, projectedPath, projectedRings, silhouettePath, trueScaleSilhouette, type Box } from '../geo/projection.ts';
import { boxLayout, boxRings, swarmLayout, type SwarmOrder } from '../geo/swarm.ts';
import { FLAG_ASPECT, flagSymbolId } from '../flags/flags.ts';
import { FlagSymbol, FullFrameSvg, useProjection, useSvgId } from '../MapCommon.tsx';
import { boxOf } from '../shared-props.ts';
import { swarmProgress } from '../timing.ts';
import type { SpriteSwarmProps, SwarmIcon } from './manifest.ts';

const POP = easeOut(cubic);
const round2 = (value: number) => Math.round(value * 100) / 100;
/** Silhouette symbols are drawn in this square. */
const SHAPE_SIZE = 100;

/**
 * Scale 0..1 of sprite `index` at fill `progress` (0..1). Each sprite pops in
 * while the next ~8% of the count appear; the front runs over count + window
 * so the last sprite is at full size exactly at progress 1.
 */
export function spriteScale(index: number, progress: number, count: number): number {
  const window = Math.max(1, count * 0.08);
  const front = Math.min(1, Math.max(0, progress)) * (count + window);
  return POP(Math.min(1, Math.max(0, (front - index) / window)));
}

export interface SwarmShapeProps {
  projection: GeoProjection;
  box: Box;
  region?: string;
  count: number;
  icon: SwarmIcon;
  iconCode?: string;
  color: string;
  showRegion: boolean;
  regionColor: string;
  order: SwarmOrder;
  seed: string;
  jitter: number;
  iconScale: number;
  /** 0..1 of the fill. */
  progress: number;
  /** Fills the area with no hole inside; the versions before it leave some where the grid does not close. */
  whole?: boolean;
  /** px; without it, `iconScale` of the spacing. */
  iconSize?: number;
}

/** The swarm inside an <svg> (shared with maps.compare). */
export function SwarmShape({ projection, box, region, count, icon, iconCode, color, showRegion, regionColor, order, seed, jitter, iconScale, progress, whole = false, iconSize }: SwarmShapeProps) {
  if ((icon === 'flag' || icon === 'shape') && !iconCode) {
    throw new Error(`runtime.render_failed: o ícone "${icon}" do data.sprite-swarm exige iconCode`);
  }
  const layout = useMemo(() => {
    const rings = region ? projectedRings(projection, mainland(countryFeature(region))) : boxRings(box);
    const placed = whole && !region ? boxLayout(box, { count, seed, order, jitter }) : swarmLayout({ rings, count, seed, order, jitter }, whole);
    return { ...placed, regionPath: region ? projectedPath(projection, countryFeature(region)) : '' };
  }, [projection, region, count, seed, order, jitter, whole, box.left, box.top, box.right, box.bottom]);
  // A `shape` swarm over a country uses the region's own scale (true area: 2 Brazils
  // inside Russia are drawn at Brazil's real size, iconScale ignored); without a region, the icon fits the cell.
  const trueScale = icon === 'shape' && region !== undefined;
  const silhouette = useMemo(() => {
    if (icon !== 'shape' || !iconCode) return '';
    return trueScale ? trueScaleSilhouette(iconCode, projection.scale()) : silhouettePath(iconCode, SHAPE_SIZE);
  }, [icon, iconCode, trueScale, projection]);
  const symbolId = useSvgId('swarm-shape');
  const width = iconSize ?? layout.spacing * iconScale;
  const height = icon === 'flag' ? width / FLAG_ASPECT : width;
  return (
    <g>
      <defs>
        {icon === 'flag' && iconCode && <FlagSymbol code={iconCode} />}
        {icon === 'shape' && trueScale && <path id={symbolId} d={silhouette} />}
        {icon === 'shape' && !trueScale && (
          <symbol id={symbolId} viewBox={`0 0 ${SHAPE_SIZE} ${SHAPE_SIZE}`}>
            <path d={silhouette} fill={color} />
          </symbol>
        )}
      </defs>
      {region && showRegion && <path d={layout.regionPath} fill={regionColor} />}
      {layout.points.map((point, i) => {
        const s = spriteScale(i, progress, count);
        if (s <= 0) return null;
        const w = width * s;
        const h = height * s;
        const x = point.x - w / 2;
        const y = point.y - h / 2;
        if (icon === 'dot') return <circle key={i} cx={point.x} cy={point.y} r={w / 2} fill={color} />;
        if (icon === 'square') return <rect key={i} x={x} y={y} width={w} height={h} fill={color} />;
        // The region-colored 3 px edge keeps overlapping true-scale shapes apart.
        if (trueScale) return <use key={i} href={`#${symbolId}`} fill={color} stroke={regionColor} strokeWidth={3} strokeLinejoin="round" transform={`translate(${round2(point.x)} ${round2(point.y)}) scale(${round2(s)})`} />;
        const href = icon === 'flag' ? `#${flagSymbolId(iconCode!)}` : `#${symbolId}`;
        return <use key={i} href={href} x={x} y={y} width={w} height={h} />;
      })}
    </g>
  );
}

/** data.sprite-swarm v2: no hole in the area, and an icon that may have its own size. */
export function SpriteSwarmV2({ props }: { props: SpriteSwarmProps }) {
  return <SpriteSwarm props={props} whole />;
}

/** data.sprite-swarm v1. */
export function SpriteSwarm({ props, whole }: { props: SpriteSwarmProps; whole?: boolean }) {
  const frame = useFrame();
  const box = boxOf(props);
  const projection = useProjection(props.projection, props.region ? [props.region] : [], box);
  const color = useColor(props.color);
  const regionColor = useColor(props.regionColor);
  return (
    <FullFrameSvg>
      <SwarmShape
        projection={projection}
        box={box}
        region={props.region}
        count={props.count}
        icon={props.icon}
        iconCode={props.iconCode}
        color={color}
        showRegion={props.showRegion}
        regionColor={regionColor}
        order={props.order}
        seed={props.seed}
        jitter={props.jitter}
        iconScale={props.iconScale}
        progress={swarmProgress(frame, props.startFrame, props.fillFrames)}
        whole={whole}
        iconSize={props.iconSize}
      />
    </FullFrameSvg>
  );
}
