import type { CSSProperties } from 'react';
import { useColor, useDiagramFont } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import { drawProgress } from '../draw.ts';
import { toPathData } from '../path.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { cellIndex, cellOpacity, cellText, columnWeights, gridSequence, tableArea, tableGeometry } from './layout.ts';
import type { TableContentProps, TableDrawProps } from './manifest.ts';

export interface TableViewProps {
  props: TableContentProps;
  x: number;
  y: number;
  width: number;
  color: string;
  headerColor: string;
  fontFamily: string;
  frame: number;
  /** Pointer of the props that hold the table ('' for the element, '/steps/1/table' in the template). */
  base: string;
}

/** The table at a frame: grid strokes, then cells. */
export function TableView({ props, x, y, width, color, headerColor, fontFamily, frame, base }: TableViewProps) {
  const area = tableArea(props, x, y, width);
  const { horizontal } = useScreen();
  const geometry = tableGeometry(props.columns.length, props.rows.length, area, horizontal ? columnWeights(props.columns, props.rows) : undefined);
  const grid = gridSequence(geometry, area, drawProgress(frame, props.drawFrames));
  const timing = { drawFrames: props.drawFrames, cellFrames: props.cellFrames };
  const columnCount = props.columns.length;
  const cell = (row: number, column: number): CSSProperties => ({
    position: 'absolute',
    left: geometry.columnLefts[column],
    top: geometry.rowTops[row + 1],
    width: geometry.columnWidths[column],
    height: area.rowHeight,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    fontFamily,
    fontSize: props.size,
    fontWeight: 600,
    lineHeight: 1,
    whiteSpace: 'nowrap',
    opacity: cellOpacity(frame, cellIndex(row, column, columnCount), timing),
  });
  return (
    <>
      <StrokeLayer paths={[{ d: toPathData(grid.strokes), color, width: props.strokeWidth }]} />
      {props.columns.map((name, j) => (
        <div key={`h${j}`} {...textMark({ prop: joinPointer(base, 'columns', j), maxLines: 1 })} style={{ ...cell(-1, j), color: headerColor }}>
          {name}
        </div>
      ))}
      {props.rows.map((row, i) =>
        props.columns.map((_, j) => (
          <div key={`c${i}-${j}`} {...textMark({ prop: joinPointer(base, 'rows', i, 'cells', j), maxLines: 1 })} style={{ ...cell(i, j), color }}>
            {cellText(row.cells, j)}
          </div>
        )),
      )}
    </>
  );
}

/** diagram.table-draw v1. */
export function TableDraw({ props }: { props: TableDrawProps }) {
  return (
    <TableView
      props={props}
      x={props.x}
      y={props.y}
      width={props.tableWidth}
      color={useColor(props.color)}
      headerColor={useColor(props.headerColor)}
      fontFamily={useDiagramFont(props.font)}
      frame={useFrame()}
      base=""
    />
  );
}
