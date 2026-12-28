import { useColor, useDiagramFont } from '../../../runtime/environment.tsx';
import { useTextOn } from '../../text-on.ts';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import { drawProgress, drawSequence } from '../../diagram/draw.ts';
import { ellipsePoints, toPathData } from '../../diagram/path.ts';
import { StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import type { MenuContentProps, MenuCursorProps } from './manifest.ts';
import { clickAt, clickState, cursorAt, cursorPolygon, hoverRow, menuHeight, menuReveal, rowHeight, rowTop, type MenuArea } from './timeline.ts';

const MENU_BACKGROUND = '#1B1B1F';
const MENU_BORDER = '#34343A';
const HOVER_BACKGROUND = '#2B2B31';

export interface MenuViewProps {
  props: MenuContentProps;
  x: number;
  y: number;
  width: number;
  frame: number;
  textColor: string;
  /** Text and check of the clicked row; without it, textColor. */
  clickedColor?: string;
  highlightColor: string;
  cursorColor: string;
  cursorOutline: string;
  fontFamily: string;
  /** Pointer of the props that hold the menu ('' for the element, '/steps/6/menu' in the template). */
  base: string;
}

/** The menu, the cursor and the click at a frame. Throws when `selected` is not an item (never repairs it). */
export function MenuView({ props, x, y, width, frame, textColor, clickedColor = textColor, highlightColor, cursorColor, cursorOutline, fontFamily, base }: MenuViewProps) {
  if (props.selected >= props.items.length) {
    throw new Error(`runtime.render_failed: ui.menu-cursor: "selected" é ${props.selected}, mas o menu tem ${props.items.length} itens (0 a ${props.items.length - 1}).`);
  }
  const area: MenuArea = { x, y, width, fontSize: props.fontSize, itemCount: props.items.length };
  const timing = { moveStart: props.moveStart, moveFrames: props.moveFrames, clickFrames: props.clickFrames };
  const cursor = cursorAt(frame, area, props.selected, timing);
  const click = clickState(frame, timing);
  const hover = click.clicked ? props.selected : hoverRow(cursor, area);
  const reveal = menuReveal(frame);
  const rh = rowHeight(props.fontSize);
  const polygon = cursorPolygon(cursor, 44, click.press);
  const checkProgress = drawProgress(frame - clickAt(timing), 8);
  const checkX = x + width - 54;
  const checkY = rowTop(area, props.selected) + rh / 2;
  const check = drawSequence(
    [
      [
        { x: checkX, y: checkY },
        { x: checkX + 9, y: checkY + 10 },
        { x: checkX + 28, y: checkY - 12 },
      ],
    ],
    checkProgress,
  );
  return (
    <>
      <div
        style={{
          position: 'absolute',
          left: x,
          top: y,
          width,
          height: menuHeight(area),
          boxSizing: 'border-box',
          background: MENU_BACKGROUND,
          border: `3px solid ${MENU_BORDER}`,
          borderRadius: 20,
          opacity: reveal.opacity,
          transform: `translateY(${reveal.dy.toFixed(3)}px)`,
        }}
      >
        {props.items.map((item, k) => (
          <div
            key={k}
            style={{
              position: 'absolute',
              left: 8,
              right: 8,
              top: rowTop(area, k) - y - 3,
              height: rh,
              borderRadius: 12,
              background: k === hover ? (click.clicked && k === props.selected ? highlightColor : HOVER_BACKGROUND) : 'transparent',
              display: 'flex',
              alignItems: 'center',
              paddingLeft: 22,
            }}
          >
            <span {...textMark({ prop: joinPointer(base, 'items', k), maxLines: 1 })} style={{ color: click.clicked && k === props.selected ? clickedColor : textColor, fontFamily, fontSize: props.fontSize, fontWeight: 500, lineHeight: 1, whiteSpace: 'nowrap' }}>
              {item}
            </span>
          </div>
        ))}
      </div>
      <StrokeLayer
        paths={[
          { d: toPathData(check.strokes), color: clickedColor, width: 5 },
          {
            d: toPathData([ellipsePoints(cursor.x, cursor.y, click.ring, click.ring, 0, Math.PI * 2, 40)]),
            color: highlightColor,
            width: 4,
            opacity: click.ringOpacity,
          },
          { d: toPathData([polygon]), color: cursorColor, width: 0, fill: true, object: 'cursor' },
          { d: toPathData([polygon]), color: cursorOutline, width: 3 },
        ]}
      />
    </>
  );
}

function MenuLayer({ props, textColor, clickedColor }: { props: MenuCursorProps; textColor: string; clickedColor: string }) {
  return (
    <MenuView
      props={props}
      x={props.x}
      y={props.y}
      width={props.menuWidth}
      frame={useFrame()}
      textColor={textColor}
      clickedColor={clickedColor}
      highlightColor={useColor(props.highlight)}
      cursorColor={useColor('fg')}
      cursorOutline={useColor('bg')}
      fontFamily={useDiagramFont(props.font)}
      base=""
    />
  );
}

/** ui.menu-cursor v1. */
export function MenuCursor({ props }: { props: MenuCursorProps }) {
  const text = useColor('fg');
  return <MenuLayer props={props} textColor={text} clickedColor={text} />;
}

/** ui.menu-cursor v2. */
export function MenuCursorV2({ props }: { props: MenuCursorProps }) {
  return <MenuLayer props={props} textColor={useTextOn(MENU_BACKGROUND, undefined)} clickedColor={useTextOn(useColor(props.highlight), undefined)} />;
}
