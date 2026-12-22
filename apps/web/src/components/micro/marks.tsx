/** Small original line drawings. Decorative unless a title is given. */

import { funnelRadius, path, type Point2 } from "@/lib/geometry";
import { cn } from "@/lib/utils";

interface MarkProps {
  className?: string;
  title?: string;
}

function Plate({ className, title, box, children }: MarkProps & { box: string; children: React.ReactNode }) {
  return (
    <svg
      viewBox={box}
      className={cn("glow", className)}
      fill="none"
      stroke="currentColor"
      strokeWidth={1}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      {children}
    </svg>
  );
}

/** Logo: an eye drawn as a lens over a grid of meridians. */
export function Logo({ className, title }: MarkProps) {
  return (
    <svg viewBox="0 0 32 32" className={className} fill="none" stroke="currentColor" strokeWidth={1.75}
      role={title ? "img" : undefined} aria-label={title} aria-hidden={title ? undefined : true}>
      <path d="M2 16C7 7.5 12 5 16 5s9 2.5 14 11c-5 8.5-10 11-14 11S7 24.5 2 16Z" />
      <circle cx="16" cy="16" r="6.5" />
      <path d="M16 9.5c-3.5 3.5-3.5 9.5 0 13M16 9.5c3.5 3.5 3.5 9.5 0 13M9.5 16h13" strokeWidth={1.25} />
    </svg>
  );
}

const FUNNEL = { width: 300, height: 240, rx: 118, ry: 22, neck: 0.24 };

/** Hyperboloid funnel: wide input, narrow engine, wide output. */
export function Funnel({ className, title }: MarkProps) {
  const { width, height, rx, ry, neck } = FUNNEL;
  const cx = width / 2;
  const level = (t: number) => height / 2 + t * (height / 2 - 32);
  const rings = [-1, -0.88, -0.72, -0.5, -0.22, 0.05, 0.3, 0.55, 0.76, 0.9, 1];
  const ribs = Array.from({ length: 24 }, (_, i) => (i / 24) * Math.PI * 2);
  const rib = (angle: number): Point2[] =>
    Array.from({ length: 33 }, (_, i) => {
      const t = -1 + i / 16;
      const r = funnelRadius(t, neck);
      return [cx + Math.cos(angle) * rx * r, level(t) + Math.sin(angle) * ry * r];
    });
  return (
    <Plate box={`0 0 ${width} ${height}`} className={className} title={title}>
      {rings.map((t) => {
        const r = funnelRadius(t, neck);
        return <ellipse key={t} cx={cx} cy={level(t)} rx={rx * r} ry={ry * r} opacity={Math.abs(t) === 1 ? 1 : 0.55} />;
      })}
      {ribs.map((angle) => (
        <path key={angle} d={path(rib(angle))} opacity={Math.sin(angle) > 0 ? 0.75 : 0.28} />
      ))}
      <path className="flow" d={`M${cx} 4V${height - 4}`} />
    </Plate>
  );
}

/** Three stacked discs, one per kind of evidence. `active` lights one of them. */
export function Discs({ className, title, active }: MarkProps & { active: number }) {
  const discs = [
    { y: 52, rx: 84, ry: 24 },
    { y: 128, rx: 108, ry: 31 },
    { y: 206, rx: 76, ry: 21 },
  ];
  return (
    <Plate box="0 0 260 260" className={className} title={title}>
      <path d="M130 2V258" strokeDasharray="2 4" opacity={0.6} />
      {discs.map(({ y, rx, ry }, index) => {
        const lit = index === active;
        return (
          <g key={y} opacity={lit ? 1 : 0.42} strokeWidth={lit ? 1.6 : 1} className="transition-opacity duration-300">
            <ellipse cx={130} cy={y} rx={rx} ry={ry} />
            <ellipse cx={130} cy={y} rx={rx * 0.62} ry={ry * 0.62} strokeDasharray={index === 0 ? undefined : index === 1 ? "6 4" : "1.5 4"} />
            <ellipse cx={130} cy={y} rx={8} ry={3} />
            {[0.4, 1.7, 2.9, 4.1, 5.3].map((angle) => {
              const x = 130 + Math.cos(angle + index) * rx * 0.8;
              const dy = y + Math.sin(angle + index) * ry * 0.8;
              return index === 0 ? (
                <rect key={angle} x={x - 3} y={dy - 3} width={6} height={6} fill="currentColor" />
              ) : (
                <rect key={angle} x={x - 3} y={dy - 3} width={6} height={6} strokeDasharray={index === 2 ? "1.5 1.5" : undefined} />
              );
            })}
          </g>
        );
      })}
    </Plate>
  );
}

/** Traces of a circuit, used beside installation steps. */
export function Circuit({ className, title }: MarkProps) {
  const rows = [30, 62, 94, 126];
  return (
    <Plate box="0 0 320 160" className={className} title={title}>
      <rect x={122} y={16} width={76} height={128} rx={3} />
      <path d="M150 16a10 10 0 0 0 20 0" />
      {rows.map((y, i) => (
        <g key={y}>
          <rect x={112} y={y - 4} width={10} height={8} />
          <rect x={198} y={y - 4} width={10} height={8} />
          <path d={`M112 ${y}H${84 - i * 10}L${64 - i * 10} ${y + (i < 2 ? -14 : 14)}H22`} />
          <circle cx={16} cy={y + (i < 2 ? -14 : 14)} r={5} />
          <path className="flow" d={`M208 ${y}H${240 + i * 12}V${80}H304`} opacity={0.8} />
        </g>
      ))}
      <circle cx={308} cy={80} r={5} fill="currentColor" />
      <path d="M136 60h48M136 80h48M136 100h30" opacity={0.6} />
    </Plate>
  );
}

/** Eight spokes, for empty states: one hub and nothing attached yet. */
export function Spokes({ className, title }: MarkProps) {
  const spokes = Array.from({ length: 8 }, (_, i) => (i * Math.PI) / 4);
  return (
    <Plate box="0 0 120 120" className={className} title={title}>
      <circle cx={60} cy={60} r={6} />
      <circle cx={60} cy={60} r={2} fill="currentColor" />
      {spokes.map((angle, i) => {
        const r = i % 2 ? 40 : 50;
        const [x, y] = [Math.cos(angle), Math.sin(angle)];
        return (
          <g key={angle}>
            <path d={path([[60 + x * 7, 60 + y * 7], [60 + x * (r - 4), 60 + y * (r - 4)]])} strokeDasharray={i % 2 ? "2 3" : undefined} />
            <circle cx={60 + x * r} cy={60 + y * r} r={4} />
          </g>
        );
      })}
    </Plate>
  );
}

/** Scanning dial used while something is running. */
export function Dial({ className, title, progress }: MarkProps & { progress: number }) {
  const ticks = Array.from({ length: 48 }, (_, i) => i / 48);
  return (
    <Plate box="0 0 120 120" className={className} title={title}>
      <circle cx={60} cy={60} r={36} strokeDasharray="1 4" className="spin-slow" />
      {ticks.map((t) => {
        const angle = t * Math.PI * 2 - Math.PI / 2;
        const lit = t * 100 < progress;
        return (
          <path
            key={t}
            d={path([
              [60 + Math.cos(angle) * 44, 60 + Math.sin(angle) * 44],
              [60 + Math.cos(angle) * (lit ? 56 : 50), 60 + Math.sin(angle) * (lit ? 56 : 50)],
            ])}
            opacity={lit ? 1 : 0.35}
            strokeWidth={lit ? 2 : 1}
          />
        );
      })}
    </Plate>
  );
}

const RINGS = [
  { r: 132, gap: 24, turn: 20 },
  { r: 106, gap: 40, turn: 200 },
  { r: 80, gap: 30, turn: 110 },
  { r: 54, gap: 50, turn: 300 },
];

/** Nested walls around one file. The openings never line up, so nothing gets straight out. */
export function Chamber({ className, title }: MarkProps) {
  const point = (r: number, degrees: number): Point2 => {
    const angle = (degrees * Math.PI) / 180;
    return [160 + Math.cos(angle) * r, 160 + Math.sin(angle) * r];
  };
  const wall = (r: number, from: number, to: number) => {
    const [[x1, y1], [x2, y2]] = [point(r, from), point(r, to)];
    return `M${x1.toFixed(1)} ${y1.toFixed(1)}A${r} ${r} 0 1 1 ${x2.toFixed(1)} ${y2.toFixed(1)}`;
  };
  return (
    <Plate box="0 0 320 320" className={className} title={title}>
      <path d="M160 0V22M160 298V320M0 160H22M298 160H320" />
      {Array.from({ length: 90 }, (_, i) => (
        <path key={i} d={path([point(146, i * 4), point(i % 5 ? 150 : 155, i * 4)])} opacity={0.5} />
      ))}
      {RINGS.map(({ r, gap, turn }, i) => (
        <g key={r}>
          <path d={wall(r, turn + gap / 2, turn - gap / 2 + 360)} strokeWidth={i === 0 ? 2 : 1} />
          <path d={wall(r - 7, turn + gap / 2, turn - gap / 2 + 360)} opacity={0.45} />
          {[turn + gap / 2, turn - gap / 2].map((angle) => (
            <path key={angle} d={path([point(r, angle), point(r - 7, angle)])} />
          ))}
        </g>
      ))}
      <circle cx={160} cy={160} r={93} strokeDasharray="1 5" className="spin-slow" />
      <path d="M147 141h19l9 9v29h-28zM166 141v9h9M153 158h16M153 165h16M153 172h9" />
    </Plate>
  );
}
