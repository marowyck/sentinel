/** Small original line drawings. Decorative unless a title is given. */

import { path, type Point2 } from "@/lib/geometry";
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
