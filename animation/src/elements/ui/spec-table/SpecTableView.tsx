import type { CSSProperties } from 'react';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import { cellValue, HEADER_HEIGHT, highlightState, ROW_HEIGHT, rowReveal, tableLayout } from './layout.ts';
import type { SpecTableFieldProps } from './manifest.ts';

const CROWN_WIDTH = 76;
/** Crown of ui.spec-table v1 and of tech-stage.scene v1 and v2. */
export const CROWN_V1 = '#FFD60A';

/** WinnerBadge: our own crown shape (three points and a band). */
export function Crown({ width, color }: { width: number; color: string }) {
  return (
    <svg width={width} height={width * 0.7} viewBox="0 0 100 70" aria-hidden="true" style={{ display: 'block' }}>
      <path d="M8 58 L4 14 L30 36 L50 4 L70 36 L96 14 L92 58 Z" fill={color} />
      <rect x={8} y={60} width={84} height={10} rx={3} fill={color} />
    </svg>
  );
}

export interface SpecTableViewProps extends SpecTableFieldProps {
  top: number;
  frame: number;
  accent: string;
  text: string;
  muted: string;
  rule: string;
  crown: string;
  fontFamily: string;
  /** Pointer of the props that hold the table ('' for the element, '/table' in a template). */
  base: string;
}

/** Spec table at a frame: header, staggered rows, column highlight and crown. */
export function SpecTableView({ columns, rows, highlight, winner, highlightAt, top, frame, accent, text, muted, rule, crown, fontFamily, base }: SpecTableViewProps) {
  const layout = tableLayout(columns.length, rows.length, top);
  const lit = highlight !== undefined && highlight < columns.length ? layout.columns[highlight] : undefined;
  const state = highlightState(frame, highlightAt);
  const cell: CSSProperties = { position: 'absolute', display: 'flex', alignItems: 'center', fontFamily, whiteSpace: 'nowrap' };
  const header = rowReveal(frame, -1);
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      {/* Row rules first, so the highlighted column paints over them. */}
      {rows.map((_, i) => {
        const reveal = rowReveal(frame, i);
        return (
          <div
            key={`rule${i}`}
            style={{ position: 'absolute', left: layout.left, top: layout.rowTops[i], width: layout.width, height: 3, background: rule, opacity: reveal.opacity, transform: `translateY(${reveal.dy.toFixed(3)}px)` }}
          />
        );
      })}
      {lit && state.column > 0 && (
        <div
          style={{
            position: 'absolute',
            left: lit.left + 6,
            top: layout.headerTop - 10,
            width: lit.width - 12,
            height: layout.bottom - layout.headerTop + 20,
            borderRadius: 22,
            background: accent,
            transformOrigin: '50% 0%',
            transform: `scaleY(${state.column.toFixed(5)})`,
          }}
        />
      )}
      {lit && winner && state.crown > 0 && (
        // The pop resizes the SVG instead of scaling it with a transform: a transformed SVG
        // was rasterized differently depending on the previous frame drawn (seek order),
        // which breaks the double-render determinism (docs/index.html#animacao-pacote).
        <div style={{ position: 'absolute', left: lit.left + lit.width / 2 - (CROWN_WIDTH * state.crown) / 2, top: layout.headerTop - 18 - CROWN_WIDTH * 0.7 * state.crown }}>
          <Crown width={CROWN_WIDTH * state.crown} color={crown} />
        </div>
      )}
      {columns.map((name, j) => (
        <div
          key={`h${j}`}
          {...textMark({ prop: joinPointer(base, 'columns', j), maxLines: 1, role: 'secondary' })}
          style={{
            ...cell,
            left: layout.columns[j].left,
            top: layout.headerTop,
            width: layout.columns[j].width,
            height: HEADER_HEIGHT,
            justifyContent: 'center',
            color: text,
            fontSize: 32,
            fontWeight: 800,
            letterSpacing: '0.06em',
            opacity: header.opacity,
            transform: `translateY(${header.dy.toFixed(3)}px)`,
          }}
        >
          {name.toUpperCase()}
        </div>
      ))}
      {rows.map((row, i) => {
        const reveal = rowReveal(frame, i);
        const rowTop = layout.rowTops[i];
        const motion: CSSProperties = { opacity: reveal.opacity, transform: `translateY(${reveal.dy.toFixed(3)}px)` };
        return (
          <div key={`r${i}`} style={motion}>
            <div
              {...textMark({ prop: joinPointer(base, 'rows', i, 'label'), maxLines: 1, role: 'secondary' })}
              style={{ ...cell, left: layout.left + 8, top: rowTop, width: layout.labelWidth - 16, height: ROW_HEIGHT, color: muted, fontSize: 28, fontWeight: 600 }}
            >
              {row.label}
            </div>
            {columns.map((_, j) => (
              <div
                key={j}
                {...textMark({ prop: joinPointer(base, 'rows', i, 'values', j), maxLines: 1, role: 'secondary' })}
                style={{ ...cell, left: layout.columns[j].left, top: rowTop, width: layout.columns[j].width, height: ROW_HEIGHT, justifyContent: 'center', color: text, fontSize: 32, fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}
              >
                {cellValue(row.values, j)}
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}
