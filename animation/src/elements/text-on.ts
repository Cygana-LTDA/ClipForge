import { screenTextColor } from './ui/device-mock/geometry.ts';
import { useColor } from '../runtime/environment.tsx';

/** The color of a text over `background` (a resolved hex): the declared one, else white or near-black, whichever contrasts more. */
export function useTextOn(background: string, declared: string | undefined): string {
  const color = useColor(declared ?? 'fg');
  return declared === undefined ? screenTextColor(background) : color;
}
