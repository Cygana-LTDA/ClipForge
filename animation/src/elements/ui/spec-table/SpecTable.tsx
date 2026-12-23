import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import type { SpecTableProps } from './manifest.ts';
import { CROWN_V1, SpecTableView } from './SpecTableView.tsx';

/** ui.spec-table v1 and v2 (`crownColor`). */
export function SpecTable({ props }: { props: SpecTableProps }) {
  return (
    <SpecTableView
      {...props}
      frame={useFrame()}
      accent={useColor(props.accent)}
      text={useColor('fg')}
      muted={useColor('muted')}
      rule="#2A2A2A"
      crown={useColor(props.crownColor ?? CROWN_V1)}
      fontFamily={useFontFamily('display')}
      base=""
    />
  );
}
