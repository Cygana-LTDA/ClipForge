import type { CSSProperties, ReactNode } from 'react'
import type { ToolId } from './tools'
import './tools.css'

/**
 * A drawing of what each tool does, made here and not cut from anybody's video. It stands still in the middle of the change, which already
 * says what it is, and moves while the pointer or the focus is on it (tools.css).
 */
const amber = '#ffb224', video = '#2f6ac6', sound = '#4cc38a', music = '#3fb3c4', dark = '#131314', grey = '#5a5a5e', ink = '#f2f2f2'

const scenes = {
  person: <><rect width="160" height="90" fill="#33465f" /><rect x="106" y="10" width="40" height="34" rx="2" fill="#8fb7dd" /><path d="M126 10v34M106 27h40" stroke="#33465f" strokeWidth="2" />
    <path d="M28 90c1-22 14-30 34-30s33 8 34 30z" fill="#d2574b" /><circle cx="62" cy="40" r="16" fill="#e6b28c" /><path d="M45 40c-2-24 36-24 34 0-4-8-10-10-16-10s-14 2-18 10z" fill="#3a2a20" /></>,
  bike: <><rect width="160" height="90" fill="#6b563c" /><rect y="66" width="160" height="24" fill="#3f3122" /><path d="M0 22h160" stroke="#806a4d" strokeWidth="3" />
    <g fill="none" stroke="#f1e6d2" strokeWidth="3" strokeLinecap="round"><circle cx="58" cy="62" r="14" /><circle cx="102" cy="62" r="14" /><path d="M58 62 72 42h22L80 62zM94 42l8 20M72 42l-4-7h-6M94 42l-3-8h8" /></g></>,
  hills: <><rect width="160" height="90" fill="#e58a4e" /><circle cx="112" cy="38" r="15" fill="#ffe0a3" /><path d="M0 90V62l34-20 30 22 34-26 62 34v18z" fill="#4b3a5e" /><path d="M0 90V74l50-12 60 14 50-10v24z" fill="#2d2440" /></>,
}
type Scene = keyof typeof scenes
type Box = { x?: number; y?: number; w?: number; h?: number }

const Shot = ({ of, x = 0, y = 0, w = 160, h = 90, fill = false }: Box & { of: Scene; fill?: boolean }) =>
  <svg x={x} y={y} width={w} height={h} viewBox="0 0 160 90" preserveAspectRatio={fill ? 'xMidYMid slice' : 'xMidYMid meet'}>{scenes[of]}</svg>

/** What changes in the example: from `a` to `b`, with the opacity from `ao` to `bo`. `cut` changes at once. */
function Go({ a = 'none', b = 'none', ao = 1, bo = 1, origin = '80px 45px', cut, at, children }: {
  a?: string; b?: string; ao?: number; bo?: number; origin?: string; cut?: boolean; at?: number; children: ReactNode
}) {
  return <g className={cut ? 'example-go example-cut' : 'example-go'} style={{ '--a': a, '--b': b, '--ao': ao, '--bo': bo, transformOrigin: origin,
    ...(at !== undefined && { animationDelay: `${-at}s` }) } as CSSProperties}>{children}</g>
}
const Clip = ({ x, w, y = 34, h = 22, color = video }: { x: number; w: number; y?: number; h?: number; color?: string }) =>
  <rect x={x} y={y} width={w} height={h} rx="3" fill={color} />
const Head = ({ x }: { x: number }) => <path d={`M${x} 18v54M${x - 4} 18h8l-4 5z`} stroke={amber} fill={amber} strokeWidth="1.5" />
const Ground = () => <rect width="160" height="90" fill={dark} />
const height = (index: number) => 8 + Math.abs(Math.sin(index * 1.7) * Math.cos(index * .6)) * 30
/** The bars of a sound; `to` says how tall each one ends, as a fraction. */
const Wave = ({ y = 45, size = 1, color = sound, to = () => 1, x = 10, n = 28 }: { y?: number; size?: number; color?: string; to?: (index: number) => number; x?: number; n?: number }) =>
  <>{Array.from({ length: n }, (_, index) => <Go key={index} b={`scaleY(${to(index)})`} origin={`0px ${y}px`}>
    <rect x={x + index * 5} y={y - height(index) * size / 2} width="3" height={height(index) * size} rx="1.5" fill={color} /></Go>)}</>
const Words = ({ children, y = 74, size = 12, x = 80, color = ink, anchor = 'middle' }: { children: ReactNode; y?: number; size?: number; x?: number; color?: string; anchor?: 'start' | 'middle' }) =>
  <text x={x} y={y} fontSize={size} fontWeight="700" textAnchor={anchor} fill={color} stroke="#000" strokeWidth={size / 7} paintOrder="stroke" strokeLinejoin="round">{children}</text>
const Lines = ({ x, y, widths, color = grey, gap = 9 }: { x: number; y: number; widths: number[]; color?: string; gap?: number }) =>
  <>{widths.map((width, index) => <rect key={index} x={x} y={y + index * gap} width={width} height="4" rx="2" fill={color} />)}</>
/** A screen standing up in the middle of the drawing. */
const Phone = ({ children }: { children: ReactNode }) => <><Ground /><svg x="58" y="5" width="45" height="80" viewBox="0 0 45 80"><rect width="45" height="80" fill="#000" />{children}</svg>
  <rect x="58" y="5" width="45" height="80" rx="2" fill="none" stroke={grey} /></>
const Arrow = ({ d }: { d: string }) => <path d={d} fill="none" stroke={amber} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
const Mark = ({ ok, x, y }: { ok: boolean; x: number; y: number }) =>
  <path d={ok ? `M${x} ${y}l4 4 7-8` : `M${x} ${y - 4}l8 8M${x + 8} ${y - 4}l-8 8`} fill="none" stroke={ok ? '#83d6a3' : '#ff9d95'} strokeWidth="2.5" strokeLinecap="round" />
const Pair = ({ left, right }: { left: ReactNode; right: ReactNode }) => <><Ground />
  <svg x="6" y="12" width="70" height="66" viewBox="0 0 70 66">{left}</svg><svg x="84" y="12" width="70" height="66" viewBox="0 0 70 66">{right}</svg></>
const Page = ({ children }: { children: ReactNode }) => <><Ground /><rect x="34" y="8" width="92" height="74" rx="4" fill="#2b2b2d" />{children}</>
const slide = (from: number) => <><Go b={`translateX(${-from}px)`}><Shot of="person" /></Go><Go a={`translateX(${from}px)`}><Shot of="bike" /></Go></>
const dip = (color: string) => <><Shot of="person" /><Go ao={0} bo={1} cut at={1.4}><Shot of="bike" /></Go><rect className="example-dip" width="160" height="90" fill={color} /></>
const silence = (index: number) => index > 7 && index < 14 || index > 20 && index < 24

const drawings: Record<ToolId, ReactNode> = {
  transcript: <><Shot of="person" /><rect x="92" y="14" width="62" height="40" rx="6" fill={ink} /><path d="M96 48l-9 12 16-7z" fill={ink} />
    <Go a="scaleX(.2)" origin="98px 0px"><Lines x={98} y={22} widths={[48, 40, 28]} color="#33465f" /></Go></>,
  'trim-words': <><Ground /><Words y={36} size={13}>olha esse giro aqui</Words><Go a="scaleX(1.7)" origin="80px 0px"><rect x="47" y="42" width="66" height="4" rx="2" fill={amber} /></Go>
    <Go a="scaleX(1.7)" origin="80px 0px"><Clip x={47} w={66} y={54} h={20} /></Go></>,
  split: <><Ground /><Go b="translateX(-6px)"><Clip x={14} w={65} /></Go><Go b="translateX(6px)"><Clip x={81} w={65} /></Go><Head x={80} /></>,
  trim: <><Ground /><rect x="14" y="34" width="132" height="22" rx="3" fill={video} opacity=".25" /><Go b="scaleX(.62)" origin="146px 0px"><Clip x={14} w={132} /></Go><Head x={64} /></>,
  move: <><Ground /><Go b="translateX(48px)"><Clip x={14} w={40} color={sound} /></Go><Go b="translateX(-44px)"><Clip x={58} w={44} /></Go><Clip x={106} w={40} color={grey} /></>,
  delete: <><Ground /><Clip x={12} w={42} /><Go b="scaleY(.2)" bo={0} origin="0px 45px"><Clip x={58} w={42} color="#b4433c" /></Go><Go b="translateX(-46px)" at={1.1}><Clip x={104} w={42} /></Go></>,
  'trim-start': <><Ground /><rect x="14" y="34" width="56" height="22" rx="3" fill={video} opacity=".25" /><Go ao={1} bo={0}><Clip x={14} w={54} color="#b4433c" /></Go><Clip x={70} w={76} /><Head x={70} /></>,
  'trim-end': <><Ground /><rect x="92" y="34" width="54" height="22" rx="3" fill={video} opacity=".25" /><Go ao={1} bo={0}><Clip x={92} w={54} color="#b4433c" /></Go><Clip x={14} w={76} /><Head x={92} /></>,
  'delete-space': <><Ground /><Clip x={12} w={42} /><rect x="58" y="34" width="42" height="22" rx="3" fill="none" stroke={grey} strokeDasharray="4 3" /><Go b="scaleY(.2)" bo={0} origin="0px 45px"><Clip x={58} w={42} color="#b4433c" /></Go><Clip x={104} w={42} /></>,
  'move-before': <><Ground /><Go b="translateX(66px)"><Clip x={14} w={62} color={grey} /></Go><Go b="translateX(-66px)"><Clip x={80} w={62} /></Go><Arrow d="M104 72H56M64 65l-8 7 8 7" /></>,
  'move-after': <><Ground /><Go b="translateX(66px)"><Clip x={14} w={62} /></Go><Go b="translateX(-66px)"><Clip x={80} w={62} color={grey} /></Go><Arrow d="M56 72h48M96 65l8 7-8 7" /></>,
  magnet: <><Ground /><Clip x={14} w={56} color={grey} /><Go a="translateX(18px)"><Clip x={72} w={58} /></Go><path d="M71 20v50" stroke={amber} strokeWidth="2" strokeDasharray="4 3" /></>,
  'split-at': <><Ground /><Clip x={14} w={65} /><Clip x={81} w={65} /><Go ao={.2}><Words x={80} y={24} size={13} color={amber}>0:12,5</Words></Go><path d="M80 30v34" stroke={amber} strokeWidth="2" /></>,
  'delete-piece': <><Ground /><Clip x={12} w={42} color={grey} /><Clip x={58} w={42} color={grey} /><Go bo={0}><Clip x={58} w={42} color="#b4433c" /></Go><Clip x={104} w={42} color={grey} /><Lines x={58} y={66} widths={[42, 28]} /></>,
  insert: <><Ground /><Go a="translateX(-20px)"><Clip x={12} w={46} /></Go><Go a="translateX(20px)"><Clip x={102} w={46} /></Go><Go a="translateY(-34px)" ao={.2}><Clip x={62} w={36} color={sound} /></Go></>,
  pauses: <><Ground /><Wave to={index => silence(index) ? 0 : 1} /><Go ao={1} bo={0}><path d="M50 72h28M114 72h14" stroke={amber} strokeWidth="3" strokeLinecap="round" /></Go></>,
  route: <><Ground /><rect x="10" y="20" width="140" height="22" rx="3" fill="#242427" /><rect x="10" y="48" width="140" height="22" rx="3" fill="#242427" /><Clip x={14} w={52} y={48} /><Go a="translateY(28px)"><Clip x={74} w={56} y={20} color={sound} /></Go></>,
  'add-track': <><Ground /><Clip x={14} w={80} y={50} /><Clip x={98} w={48} y={50} /><Go a="translateY(16px)" ao={0}><rect x="14" y="22" width="132" height="22" rx="3" fill="none" stroke={amber} strokeWidth="2" strokeDasharray="5 4" /><Arrow d="M80 28v10M75 33h10" /></Go></>,
  'fast-fade': <><Shot of="hills" /><Go ao={.85} bo={.15}><Shot of="person" /></Go><Arrow d="M112 70l10-10-10-10M126 70l10-10-10-10" /></>,

  broll: <><Shot of="person" /><Go ao={0} cut><Shot of="hills" /></Go><rect y="72" width="160" height="18" fill="#000a" /><Wave y={81} size={.4} /></>,

  music: <><Ground /><Wave y={28} size={.9} /><Wave y={66} size={.9} color={music} to={index => silence(index) ? 1 : .35} /></>,
  voice: <><Ground /><Wave to={index => index % 3 ? .2 : 1.15} /></>,
  'mix-track': <><Ground />{[36, 80, 124].map((x, index) => <g key={x}><path d={`M${x} 14v62`} stroke={grey} strokeWidth="4" strokeLinecap="round" />
    <Go a="translateY(22px)" b={`translateY(${[-14, 4, -6][index]}px)`}><rect x={x - 10} y="38" width="20" height="10" rx="3" fill={index ? sound : amber} /></Go></g>)}</>,
  'sound-fade': <><Ground /><Wave to={index => Math.max(.08, Math.min(1, Math.min(index, 27 - index) / 9))} /><path d="M10 66Q40 66 56 24h48q16 42 46 42" fill="none" stroke={amber} strokeWidth="2" /></>,
  'voice-comparison': <Pair left={<><Wave x={2} n={13} y={33} /><Words x={35} y={62} size={9}>antes</Words></>} right={<><Wave x={2} n={13} y={33} to={index => index % 3 ? .2 : 1.1} /><Words x={35} y={62} size={9} color={amber}>depois</Words></>} />,
  'audio-recovery': <><Ground /><Go bo={.05}><path d={`M8 45${Array.from({ length: 36 }, (_, index) => `l4 ${index % 2 ? 9 : -9}`).join('')}`} fill="none" stroke={grey} strokeWidth="1.5" /></Go><Wave to={() => 1.1} size={.9} /></>,

  title: <><Shot of="bike" /><Go a="translateY(16px)" ao={0}><Words y={34} size={21}>Olha isso</Words></Go></>,
  'segment-title': <><Shot of="person" /><Go ao={.3}><rect x="8" y="10" width="78" height="20" rx="4" fill={amber} /><text x="47" y="25" fontSize="13" fontWeight="700" textAnchor="middle" fill="#1b1200">Parte 1</text></Go><rect x="8" y="78" width="144" height="5" rx="2" fill="#7146b8" /></>,
  'delete-title': <><Shot of="bike" /><Go bo={0} b="scale(.6)" origin="80px 28px"><Words y={34} size={21}>Olha isso</Words></Go></>,

  'word-captions': <><Shot of="person" /><Go ao={0} cut at={2}><Words x={48}>olha</Words></Go><Go ao={0} cut at={1.5}><Words x={82}>esse</Words></Go><Go ao={0} cut at={1}><Words x={114} color={amber}>giro</Words></Go></>,
  'caption-style': <><Shot of="hills" /><Go bo={0} cut><Words y={74} size={11}>olha esse giro</Words></Go><Go ao={0} cut><Words y={76} size={18} color="#ffe24a">OLHA ESSE GIRO</Words></Go></>,
  highlight: <><Shot of="person" /><Words x={42} y={74}>olha</Words><Go a="translateX(-37px) scaleX(.95)" origin="80px 70px"><rect x="62" y="61" width="36" height="17" rx="4" fill={amber} /></Go><Words x={80} y={74}>esse</Words><Words x={114} y={74}>giro</Words></>,
  'put-caption': <><Shot of="bike" /><Go bo={0} cut><Words>olha ese jiro</Words></Go><Go ao={0} cut><Words>olha esse giro</Words></Go><Arrow d="M122 60l14-14 6 6-14 14-8 2z" /></>,
  'layout-caption': <><Shot of="person" /><Go b="translateY(-44px)"><Words y={68}>olha</Words><Words y={82}>esse giro</Words></Go><Arrow d="M140 74V30M134 37l6-7 6 7" /></>,
  captions: <><Shot of="hills" /><Go bo={0}><Words>olha esse giro</Words></Go></>,
  'delete-caption': <><Ground /><Clip x={12} w={40} color="#a86c14" /><Go bo={0} b="scaleY(.2)" origin="0px 45px"><Clip x={56} w={48} color="#b4433c" /></Go><Clip x={108} w={40} color="#a86c14" /></>,

  cut: <><Shot of="person" /><Go ao={0} cut at={1.4}><Shot of="bike" /></Go><path d="M80 0v90" stroke={amber} strokeWidth="2" strokeDasharray="5 4" /></>,
  dissolve: <><Shot of="person" /><Go ao={0}><Shot of="bike" /></Go></>,
  'slide-left': slide(160), 'slide-right': slide(-160), 'dip-black': dip('#000'), 'dip-white': dip('#fff'),
  'image-fade': <><rect width="160" height="90" fill="#000" /><Go ao={0}><Shot of="hills" /></Go></>,

  'zoom-in': <><Go b="scale(1.8)" origin="62px 40px"><Shot of="person" /></Go><Arrow d="M20 20l14 10M140 70l-14-10M34 21v9h-9M126 69v-9h9" /></>,
  'zoom-out': <><Go a="scale(1.8)" origin="62px 40px"><Shot of="person" /></Go><Arrow d="M34 30 20 20M126 60l14 10M20 29v-9h9M140 61v9h-9" /></>,
  'zoom-punch': <><Shot of="person" /><Go ao={0} cut at={1.4}><g transform="translate(-62 -40) scale(2)"><Shot of="person" /></g></Go></>,
  'zoom-slow': <><Go b="scale(1.35)" origin="80px 60px" at={1.5}><Shot of="bike" /></Go><rect x="10" y="80" width="140" height="4" rx="2" fill="#0008" /><Go a="scaleX(.05)" origin="10px 0px"><rect x="10" y="80" width="140" height="4" rx="2" fill={amber} /></Go></>,
  framing: <><Shot of="hills" /><path d="M0 0h160v90H0z" fill="#0006" /><Go b="translateX(74px)"><rect x="12" y="8" width="62" height="74" rx="3" fill="#fff2" stroke={amber} strokeWidth="3" /></Go></>,
  reframing: <><Go b="translateX(56px)"><Shot of="person" x={-10} /></Go><Go b="translateX(56px)" at={1.2}><rect x="24" y="8" width="56" height="74" rx="3" fill="none" stroke={amber} strokeWidth="3" /></Go></>,

  'blurred-fit': <Phone><g className="example-blur"><Shot of="bike" x={-45} w={142} h={80} /></g><Go a="scale(.8)" origin="22px 40px"><Shot of="bike" y={27} w={45} h={26} /></Go></Phone>,
  'full-screen': <Phone><Go a="translateX(12px)" b="translateX(-12px)"><Shot of="bike" x={-49} w={142} h={80} /></Go></Phone>,
  'picture-in-picture': <><Shot of="hills" /><Go a="scale(2.2)" origin="146px 80px"><Shot of="person" x={94} y={50} w={56} h={32} /><rect x="94" y="50" width="56" height="32" fill="none" stroke={ink} strokeWidth="2" /></Go></>,
  crop: <><Shot of="bike" /><Go a="translateX(-34px)"><rect width="34" height="90" fill="#000d" /><path d="M34 0v90" stroke={amber} strokeWidth="2" /></Go><Go a="translateX(34px)"><rect x="126" width="34" height="90" fill="#000d" /><path d="M126 0v90" stroke={amber} strokeWidth="2" /></Go></>,
  motion: <><Ground /><Go a="translate(-34px, 14px) rotate(-12deg) scale(.7)" b="translate(26px, -4px) rotate(6deg)" ao={.4}><Shot of="person" x={44} y={24} w={72} h={42} /></Go><path d="M30 72q50 10 90-34" fill="none" stroke={amber} strokeWidth="2" strokeDasharray="4 4" /></>,
  blur: <><Shot of="person" /><Go ao={0}><rect width="160" height="90" fill="#33465f" /><g className="example-blur"><Shot of="person" /></g></Go></>,

  'color-all': <><Shot of="hills" /><g className="example-grey"><svg width="80" height="90" viewBox="0 0 80 90">{scenes.hills}</svg></g><Go a="translateX(-30px)" b="translateX(30px)"><path d="M80 0v90" stroke={ink} strokeWidth="2" /><circle cx="80" cy="45" r="6" fill={ink} /></Go></>,
  graphics: <><Shot of="person" /><rect x="88" y="20" width="62" height="54" rx="5" fill="#0b0b0ccc" />{[24, 36, 18, 42].map((size, index) => <Go key={size} a="scaleY(.1)" origin="0px 68px" at={1.8 - index * .2}><rect x={96 + index * 13} y={68 - size} width="9" height={size} rx="2" fill={index === 3 ? amber : music} /></Go>)}</>,

  history: <><Ground />{[0, 1, 2].map(index => <Go key={index} a={`translateY(${index * 8}px)`} ao={.4}><rect x={30 + index * 8} y={14 + index * 20} width="92" height="17" rx="3" fill={index ? '#38383a' : amber} /><rect x={36 + index * 8} y={20 + index * 20} width={46 - index * 8} height="4" rx="2" fill={index ? '#8d8d92' : '#1b1200'} /></Go>)}</>,
  'new-version': <><Ground /><Go a="translateX(-26px)" ao={0} at={1.8}><Clip x={14} w={42} /></Go><Go a="translateX(-26px)" ao={0} at={1.5}><Clip x={60} w={30} color={sound} /></Go><Go a="translateX(-26px)" ao={0}><Clip x={94} w={52} color="#7146b8" /></Go></>,
  source: <><Ground /><rect x="14" y="34" width="132" height="22" rx="3" fill={video} opacity=".25" /><Clip x={34} w={26} /><Clip x={84} w={34} /><Go bo={.1}><rect x="14" y="34" width="20" height="22" rx="3" fill={grey} /><rect x="60" y="34" width="24" height="22" fill={grey} /><rect x="118" y="34" width="28" height="22" rx="3" fill={grey} /></Go></>,
  activity: <><Ground /><circle cx="80" cy="45" r="30" fill="none" stroke={grey} strokeWidth="5" /><path d="M80 45V24" stroke={ink} strokeWidth="3" strokeLinecap="round" /><Go a="rotate(-60deg)" b="rotate(150deg)"><path d="M80 45V30" stroke={amber} strokeWidth="4" strokeLinecap="round" /></Go></>,

  renders: <><Ground />{(['person', 'bike', 'hills'] as const).map((of, index) => <Go key={of} a="translateY(14px)" ao={.1} at={1.8 - index * .3}><Shot of={of} x={16 + index * 45} y={11} w={38} h={68} fill /></Go>)}</>,
  candidates: <><Ground /><Clip x={10} w={140} y={52} color="#24406d" /><Go a="scaleY(.2)" origin="0px 63px" at={1.6}><Clip x={34} w={26} y={52} color={amber} /></Go><Go a="scaleY(.2)" origin="0px 63px"><Clip x={92} w={34} y={52} color={amber} /></Go><Words y={40} size={13} x={47} color={amber}>92</Words><Words y={40} size={13} x={109} color={amber}>87</Words></>,
  'new-cut': <><Ground /><Clip x={10} w={140} color="#24406d" /><Go a="scaleX(2.2)" origin="80px 0px"><Clip x={52} w={56} color={amber} /></Go><Words y={76} size={10} x={52}>começo</Words><Words y={76} size={10} x={108}>fim</Words></>,
  metrics: <><Ground /><path d="M16 74h130" stroke={grey} strokeWidth="2" /><Go a="scaleY(.2)" origin="0px 74px"><path d="M20 66 48 52 74 58l28-26 38-16" fill="none" stroke={amber} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" /></Go></>,

  segment: <><Shot of="bike" /><circle cx="80" cy="42" r="15" fill="#000a" /><path d="M75 34l13 8-13 8z" fill={ink} /><rect y="80" width="160" height="5" fill="#0009" /><Go a="scaleX(.1)" b="scaleX(.9)" origin="0px 0px"><rect y="80" width="160" height="5" fill={amber} /></Go></>,
  frame: <><Go a="scale(1.08)"><Shot of="person" /></Go><Go ao={0} bo={0} at={1.3}><rect width="160" height="90" fill="#fff" /></Go><Arrow d="M10 24V10h14M136 10h14v14M150 66v14h-14M24 80H10V66" /></>,
  board: <><Ground />{Array.from({ length: 6 }, (_, index) => <Go key={index} ao={.1} at={2.1 - index * .2}><Shot of={(['person', 'bike', 'hills'] as const)[index % 3]} x={8 + index % 3 * 49} y={index > 2 ? 48 : 12} w={46} h={30} fill /></Go>)}</>,
  audio: <><Ground /><Wave size={.9} /><Go a="translateX(-60px)" b="translateX(60px)"><path d="M80 14v62" stroke={amber} strokeWidth="2" /></Go></>,
  comparison: <><Shot of="hills" /><svg width="80" height="90" viewBox="0 0 80 90">{scenes.person}</svg><Go a="scaleY(.2)"><path d="M80 0v90" stroke={amber} strokeWidth="3" /></Go><Words x={40} y={82} size={9}>agora</Words><Words x={120} y={82} size={9}>original</Words></>,
  'text-legibility': <><Shot of="hills" /><Words>olha esse giro</Words><Go a="scale(1.3)" ao={0} origin="80px 70px"><rect x="24" y="58" width="112" height="22" rx="3" fill="none" stroke="#83d6a3" strokeWidth="2" /></Go><Mark ok x={142} y={70} /></>,
  qc: <Page><Lines x={62} y={22} widths={[50, 38, 46]} gap={18} color="#8d8d92" /><Go ao={0} at={2}><Mark ok x={44} y={24} /></Go><Go ao={0} at={1.6}><Mark ok x={44} y={42} /></Go><Go ao={0} at={1.2}><Mark ok={false} x={44} y={60} /></Go></Page>,
  'audio-level': <><Ground /><path d="M36 70a44 44 0 0 1 88 0" fill="none" stroke={grey} strokeWidth="8" strokeLinecap="round" /><path d="M66 28a44 44 0 0 1 28 0" fill="none" stroke="#83d6a3" strokeWidth="8" /><Go a="rotate(-62deg)" b="rotate(0deg)" origin="80px 70px"><path d="M80 70V36" stroke={amber} strokeWidth="4" strokeLinecap="round" /></Go></>,
  export: <><Ground /><svg x="24" y="14" width="80" height="46" viewBox="0 0 160 90">{scenes.bike}</svg><Go a="translateY(-10px)" ao={.3}><Arrow d="M128 22v28M117 40l11 11 11-11" /></Go><rect x="24" y="72" width="112" height="6" rx="3" fill="#38383a" /><Go a="scaleX(.1)" origin="24px 0px"><rect x="24" y="72" width="112" height="6" rx="3" fill={amber} /></Go></>,
  accounts: <><Ground />{[0, 1, 2].map(index => <Go key={index} a={`translateX(${(1 - index) * 46}px)`}><Shot of="person" x={15 + index * 46} y={14} w={38} h={54} fill /><circle cx={34 + index * 46} cy="78" r="5" fill={[amber, sound, music][index]} /></Go>)}</>,
  context: <><Page><Lines x={44} y={18} widths={[70, 58, 66]} color="#8d8d92" /></Page><Go a="translateY(-12px)" ao={.3}><Shot of="person" x={44} y={48} w={32} h={24} fill /><Shot of="bike" x={82} y={48} w={32} h={24} fill /></Go></>,

  undo: <><Ground /><Go a="translateX(46px)"><Clip x={18} w={64} /></Go><Arrow d="M124 26a22 22 0 0 0-44-4M80 12v11h11" /></>,
  redo: <><Ground /><Go b="translateX(46px)"><Clip x={18} w={64} /></Go><Arrow d="M36 26a22 22 0 0 1 44-4M80 12v11H69" /></>,
  search: <Page>{[0, 1, 2, 3].map(index => <rect key={index} x={42 + index % 2 * 40} y={34 + Math.floor(index / 2) * 22} width="34" height="17" rx="3" fill={index ? '#48484b' : amber} />)}<rect x="42" y="16" width="74" height="11" rx="3" fill={dark} /><Go a="scaleX(.1)" origin="46px 0px"><rect x="46" y="20" width="36" height="3" rx="1.5" fill={ink} /></Go></Page>,

  escuta: <><Shot of="person" /><Wave y={20} size={.5} /><rect x="22" y="58" width="116" height="24" rx="4" fill="#000a" /><Words y={74} size={11}>olha esse giro</Words><Go a="scale(.4)" ao={0} origin="140px 18px"><circle cx="140" cy="18" r="11" fill="#1c3125" /><Mark ok x={135} y={18} /></Go></>,
  vozes: <><Ground /><Wave y={30} size={.8} n={14} /><Wave x={80} y={62} size={.8} n={14} color="#f0a58f" /><Go a="translateX(-60px)" b="translateX(60px)"><path d="M80 10v70" stroke={amber} strokeWidth="2" /></Go></>,
  trechos: <><Ground /><Shot of="person" x={10} y={8} w={56} h={32} /><Shot of="bike" x={94} y={8} w={56} h={32} /><Go a="translateY(-14px)" ao={.2}><Clip x={14} w={40} y={56} /><Clip x={98} w={48} y={56} /></Go><Clip x={57} w={38} y={56} color={sound} /></>,
  trilha: <><Ground /><Wave y={34} size={.9} color={music} to={index => index < 14 ? .3 : 1.2} /><Go ao={.1}><path d="M80 10v52" stroke={amber} strokeWidth="2" strokeDasharray="4 3" /></Go><Clip x={14} w={64} y={66} h={14} /><Clip x={81} w={66} y={66} h={14} /></>,
  previa: <><Ground />{Array.from({ length: 8 }, (_, index) => <Go key={index} ao={.15} at={2.2 - index * .15}><Shot of={(['person', 'bike', 'hills'] as const)[index % 3]} x={12 + index % 4 * 35} y={index > 3 ? 47 : 6} w={31} h={37} fill /></Go>)}</>,
  resumo: <><Page><Lines x={44} y={18} widths={[70, 48, 60]} color="#8d8d92" /></Page>{[amber, sound, music].map((color, index) => <Go key={color} a="translateY(10px)" ao={.2} at={1.7 - index * .25}><rect x={44 + index * 22} y="54" width="17" height="17" rx="4" fill={color} /></Go>)}</>,
}

export default function ToolExample({ id }: { id: ToolId }) {
  return <svg className="tool-example" viewBox="0 0 160 90" aria-hidden="true">{drawings[id]}</svg>
}
