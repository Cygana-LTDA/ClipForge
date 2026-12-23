import { screenTextColor } from './ui/device-mock/geometry.ts';
import { useColor, useSurface } from '../runtime/environment.tsx';

/** The color of a text over `background` (a resolved hex): the declared one, else white or near-black, whichever contrasts more. */
export function useTextOn(background: string, declared: string | undefined): string {
  const color = useColor(declared ?? 'fg');
  return declared === undefined ? screenTextColor(background) : color;
}

/** The color of a filled shape: the declared one, else the accent that shows on this ground (the ink, where the ground is the accent). */
export function useFillOn(declared: string | undefined): string {
  const { outline } = useSurface();
  return useColor(declared ?? outline);
}
