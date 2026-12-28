/** Pure geometry of basic.block (no React). */
import type { ResolvedScene } from '../../../composition/types.ts';
import type { BlockCorners, BlockProps } from './manifest.ts';

const middle = ({ x, y, width, height }: Pick<BlockProps, 'x' | 'y' | 'width' | 'height'>) => ({ x: x + width / 2, y: y + height / 2 });

/** Middles of the blocks of the scene that enter together: the ones that say the same total and move. */
export function groupOf(scene: ResolvedScene, own: BlockProps): { own: { x: number; y: number }; group: { x: number; y: number }[] } {
  const blocks = (scene.layers ?? []).filter(({ element }) => element.id === 'basic.block').map(({ props }) => props as unknown as BlockProps);
  return { own: middle(own), group: blocks.filter(({ still, count }) => !still && count === own.count).map(middle) };
}

/** `border-radius` with the corners of one side only. */
export function cornerRadius(corners: BlockCorners, radius: number): string {
  const round = (...sides: BlockCorners[]) => (corners === 'all' || sides.includes(corners) ? `${radius}px` : '0');
  return [round('top', 'left'), round('top', 'right'), round('bottom', 'right'), round('bottom', 'left')].join(' ');
}
