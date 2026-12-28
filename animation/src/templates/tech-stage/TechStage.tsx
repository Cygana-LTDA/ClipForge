import type { ReactNode } from 'react';
import { ContainerCaption } from '../../elements/text/caption/Caption.tsx';
import { CHIP_FACE_V1, CHIP_FACE_V2, chipEntrance, type ChipFace } from '../../elements/label/chip/chip.ts';
import { ChipView } from '../../elements/label/chip/ChipView.tsx';
import { leaderProgress } from '../../elements/label/leader-line/geometry.ts';
import { LeaderLineView } from '../../elements/label/leader-line/LeaderLineView.tsx';
import { FootnoteView } from '../../elements/label/source-footnote/FootnoteView.tsx';
import { Device } from '../../elements/ui/device-mock/DeviceMock.tsx';
import { deviceEntrance, screenTextColor } from '../../elements/ui/device-mock/geometry.ts';
import { MASCOT_ALERT_V1 } from '../../elements/ui/reaction-mascot/MascotView.tsx';
import { CornerMascot } from '../../elements/ui/reaction-mascot/ReactionMascot.tsx';
import { CROWN_V1, SpecTableView } from '../../elements/ui/spec-table/SpecTableView.tsx';
import { useColor, useFontFamily } from '../../runtime/environment.tsx';
import { useFrame } from '../../runtime/frame-context.tsx';
import { joinPointer } from '../../runtime/text-marks.ts';
import {
  CHIP_Y,
  DEVICE_BASELINE,
  DEVICE_ENTER,
  DEVICE_STAGGER,
  deviceCenters,
  deviceWidths,
  FOOTNOTE_SIZE,
  FOOTNOTE_TOP,
  LABEL_DELAY,
  LABEL_DRAW,
  LABEL_LINE_BOTTOM,
  LABEL_LINE_TOP,
  LABEL_SIZE,
  MASCOT_SIZE,
  TABLE_TOP,
} from './layout.ts';
import type { TechStageDevice, TechStageProps } from './manifest.ts';

function DeviceStage({ devices, labelStyle, frame, chipFace }: { devices: TechStageDevice[]; labelStyle: 'leader' | 'chip'; frame: number; chipFace: ChipFace }) {
  const fg = useColor('fg');
  const chipBackground = useColor('#1C1C1C');
  const accent = useColor('accent');
  const frameColor = useColor('#202020');
  const family = useFontFamily('display');
  const chipFamily = useFontFamily(chipFace.font);
  const widths = deviceWidths(devices.map((d) => d.kind));
  const centers = deviceCenters(widths);
  return (
    <>
      {devices.map((device, i) => {
        const entrance = deviceEntrance(frame - i * DEVICE_STAGGER, DEVICE_ENTER);
        return (
          <ScreenColor key={`d${i}`} value={device.screenColor}>
            {(screenColor) => (
              <Device
                kind={device.kind}
                x={centers[i]}
                bottom={DEVICE_BASELINE}
                width={widths[i]}
                image={device.image}
                screenColor={screenColor}
                screenText={device.screenText}
                frameColor={frameColor}
                textColor={screenTextColor(screenColor)}
                fontFamily={family}
                opacity={entrance.opacity}
                dy={entrance.dy}
                mark={{ prop: joinPointer('/devices', i, 'screenText'), maxLines: 2 }}
              />
            )}
          </ScreenColor>
        );
      })}
      {devices.map((device, i) => {
        if (device.label === undefined) return null;
        const local = frame - i * DEVICE_STAGGER - LABEL_DELAY;
        if (local < 0) return null;
        const mark = { prop: joinPointer('/devices', i, 'label'), place: '/labelStyle', maxLines: 1, role: 'secondary' as const };
        if (labelStyle === 'chip') {
          const entrance = chipEntrance(local, 6);
          return (
            <ChipView
              key={`l${i}`}
              text={device.label}
              x={centers[i]}
              y={CHIP_Y}
              align="center"
              size={LABEL_SIZE}
              dotColor={accent}
              background={chipBackground}
              textColor={fg}
              fontFamily={chipFamily}
              tracking={chipFace.tracking}
              opacity={entrance.opacity}
              dy={entrance.dy}
              mark={mark}
            />
          );
        }
        const progress = leaderProgress(local, LABEL_DRAW);
        return (
          <LeaderLineView
            key={`l${i}`}
            text={device.label}
            anchorX={Math.round(centers[i])}
            anchorY={LABEL_LINE_TOP}
            labelX={Math.round(centers[i])}
            labelY={LABEL_LINE_BOTTOM}
            size={LABEL_SIZE}
            color={fg}
            textColor={fg}
            fontFamily={family}
            line={progress.line}
            textOpacity={progress.text}
            mark={mark}
          />
        );
      })}
    </>
  );
}

/** Resolves a color prop inside a list item (hooks cannot run in a loop of variable length). */
function ScreenColor({ value, children }: { value: string; children: (color: string) => ReactNode }) {
  return <>{children(useColor(value))}</>;
}

function Stage({ props, chipFace, captionVersion }: { props: TechStageProps; chipFace: ChipFace; captionVersion?: number }) {
  const frame = useFrame();
  const background = useColor(props.background);
  const accent = useColor(props.accent);
  const crown = useColor(props.table?.crownColor ?? CROWN_V1);
  const alert = useColor(props.mascotAlertColor ?? MASCOT_ALERT_V1);
  const fg = useColor('fg');
  const muted = useColor('muted');
  const body = useFontFamily('body');
  const display = useFontFamily('display');
  return (
    <div style={{ position: 'absolute', inset: 0, background }}>
      {props.stage === 'devices' && props.devices && <DeviceStage devices={props.devices} labelStyle={props.labelStyle} frame={frame} chipFace={chipFace} />}
      {props.stage === 'table' && props.table && (
        <SpecTableView {...props.table} top={TABLE_TOP} frame={frame} accent={accent} text={fg} muted={muted} rule="#2A2A2A" crown={crown} fontFamily={display} base="/table" />
      )}
      {props.footnote !== undefined && (
        <FootnoteView text={props.footnote} top={FOOTNOTE_TOP} size={FOOTNOTE_SIZE} color={muted} fontFamily={body} mark={{ prop: '/footnote', role: 'secondary', maxLines: 2 }} />
      )}
      {props.mascot && <CornerMascot poses={props.mascotPoses} corner={props.mascotCorner} size={MASCOT_SIZE} color={accent} alert={alert} frame={frame} />}
      {props.caption.mode !== 'none' && (
        <ContainerCaption mode={props.caption.mode} props={props.caption} mark={{ prop: '/caption/mode', place: '/caption/y', role: 'caption' }} version={captionVersion} />
      )}
    </div>
  );
}

/** tech-stage.scene v1 ("Palco preto tech", F4): chip labels in label.chip v1's face. Frames unchanged since F4. */
export function TechStage({ props }: { props: TechStageProps }) {
  return <Stage props={props} chipFace={CHIP_FACE_V1} />;
}

/** tech-stage.scene v2 (F5): the same scene with chip labels in JetBrains Mono (label.chip v2's face). */
export function TechStageV2({ props }: { props: TechStageProps }) {
  return <Stage props={props} chipFace={CHIP_FACE_V2} />;
}

/** tech-stage.scene v3: the caption follows text.caption v5; crown and antenna in the declared color. */
export function TechStageV3({ props }: { props: TechStageProps }) {
  return <Stage props={props} chipFace={CHIP_FACE_V2} captionVersion={5} />;
}

/** tech-stage.scene v4: the caption follows text.caption v7. */
export function TechStageV4({ props }: { props: TechStageProps }) {
  return <Stage props={props} chipFace={CHIP_FACE_V2} captionVersion={7} />;
}
