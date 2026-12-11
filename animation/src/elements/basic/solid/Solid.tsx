import { useColor } from '../../../runtime/environment.tsx';
import type { SolidProps } from './manifest.ts';

/** basic.solid v1 — static fill; no time dependence. */
export function Solid({ props }: { props: SolidProps }) {
  const color = useColor(props.color);
  return <div style={{ position: 'absolute', inset: 0, background: color }} />;
}
