"use client";

import { useId, useState } from "react";
import { path, type Point2 } from "@/lib/geometry";
import { formatDate } from "@/lib/utils";

export interface TrendPoint {
  id: string;
  date: string;
  value: number;
  note?: string;
}

const WIDTH = 640;
const HEIGHT = 190;
const PAD = { top: 14, right: 16, bottom: 26, left: 44 };

/** One measure over time, with a crosshair and a table for assistive technology. */
export function Trend({ points, name, max }: { points: TrendPoint[]; name: string; max?: number }) {
  const [active, setActive] = useState<number | null>(null);
  const title = useId();
  if (points.length < 2) {
    return (
      <p className="py-8 text-center text-muted">
        {points.length === 0 ? "No completed analysis yet." : "One analysis so far. The trend starts with the second."}
      </p>
    );
  }
  const top = max ?? niceCeiling(Math.max(...points.map((p) => p.value)));
  const x = (i: number) => PAD.left + (i / (points.length - 1)) * (WIDTH - PAD.left - PAD.right);
  const y = (value: number) => HEIGHT - PAD.bottom - (value / top) * (HEIGHT - PAD.top - PAD.bottom);
  const line: Point2[] = points.map((p, i) => [x(i), y(p.value)]);
  const shown = active === null ? null : points[active];

  function follow(event: React.PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const position = ((event.clientX - box.left) / box.width) * WIDTH;
    const ratio = (position - PAD.left) / (WIDTH - PAD.left - PAD.right);
    setActive(Math.min(points.length - 1, Math.max(0, Math.round(ratio * (points.length - 1)))));
  }

  function step(event: React.KeyboardEvent) {
    const change = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!change) return;
    event.preventDefault();
    setActive((now) => Math.min(points.length - 1, Math.max(0, (now ?? points.length - 1) + change)));
  }

  return (
    <figure className="relative">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        className="w-full touch-pan-y text-ink"
        role="img"
        aria-labelledby={title}
        tabIndex={0}
        onPointerMove={follow}
        onPointerLeave={() => setActive(null)}
        onKeyDown={step}
        onBlur={() => setActive(null)}
      >
        <title id={title}>{`${name}, from ${points[0].value} to ${points.at(-1)?.value}`}</title>
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <path d={`M${PAD.left} ${y(top * t)}H${WIDTH - PAD.right}`} stroke="var(--color-line)" />
            <text x={PAD.left - 8} y={y(top * t) + 3.5} textAnchor="end" fontSize={10} fill="var(--color-muted)">
              {Math.round(top * t * 10) / 10}
            </text>
          </g>
        ))}
        {[0, points.length - 1].map((i) => (
          <text key={i} x={x(i)} y={HEIGHT - 6} textAnchor={i ? "end" : "start"} fontSize={10} fill="var(--color-muted)">
            {formatDate(points[i].date).split(",")[0]}
          </text>
        ))}
        {active !== null && <path d={`M${x(active)} ${PAD.top}V${HEIGHT - PAD.bottom}`} stroke="var(--color-edge)" strokeDasharray="2 3" />}
        <path d={path(line)} fill="none" stroke="currentColor" strokeWidth={2} strokeLinejoin="round" className="glow" />
        {line.map(([cx, cy], i) => (
          <circle
            key={points[i].id}
            cx={cx}
            cy={cy}
            r={i === active ? 5 : points.length > 24 && i !== points.length - 1 ? 0 : 4}
            fill={i === active ? "var(--color-ink)" : "var(--color-panel)"}
            stroke="currentColor"
            strokeWidth={2}
          />
        ))}
      </svg>
      {shown && active !== null && (
        <div
          role="status"
          className="pointer-events-none absolute top-0 border border-edge bg-raised px-3 py-2 text-xs"
          style={active / points.length < 0.5 ? { right: 0 } : { left: `${(PAD.left / WIDTH) * 100}%` }}
        >
          <p className="font-medium">{`${name}: ${shown.value}`}</p>
          <p className="text-muted">{formatDate(shown.date)}</p>
          {shown.note && <p className="text-muted">{shown.note}</p>}
        </div>
      )}
      <table className="sr-only">
        <caption>{name}</caption>
        <tbody>
          {points.map((p) => (
            <tr key={p.id}>
              <th scope="row">{formatDate(p.date)}</th>
              <td>{p.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

export function niceCeiling(value: number): number {
  if (value <= 0) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 5, 10].find((s) => s * magnitude >= value) ?? 10;
  return step * magnitude;
}
