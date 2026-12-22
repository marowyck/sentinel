"use client";

import { useState } from "react";
import { selfScan } from "@/lib/self-scan";
import type { Severity } from "@/lib/types";
import { formatNumber, label, plural } from "@/lib/utils";
import { SeverityMark } from "../ui/marks";

const { graph, worst, summary } = selfScan;
const files = graph.nodes.filter((f) => !f.test).sort((a, b) => a.id.localeCompare(b.id));
const tallest = Math.max(...files.map((f) => f.loc));
const STEP = 8;
const HEIGHT = 420;
const width = files.length * STEP;
const top = (loc: number) => HEIGHT - Math.max(3, (loc / tallest) * (HEIGHT - 24));

/** Neighbouring files of the same package, for the labels on the ground line. */
const groups = files.reduce<{ name: string; count: number }[]>((all, file) => {
  const name = file.id.split("/").slice(0, 2).join("/");
  const last = all.at(-1);
  if (last?.name === name) last.count++;
  else all.push({ name, count: 1 });
  return all;
}, []);

/** Every source file side by side, as tall as it is long. */
export function Elevation() {
  const [at, setAt] = useState(() => files.findIndex((f) => f.loc === tallest));
  const file = files[at];
  const severity: Severity | undefined = worst[file.id];

  return (
    <section className="sheet pb-16 pt-2 lg:pb-24">
      <div className="border">
        <div className="grid gap-x-10 gap-y-5 p-5 lg:grid-cols-[1fr_auto] lg:p-7">
          <h2 className="display text-2xl sm:text-3xl">
            This is Sentinel, <br />
            one column per file.
          </h2>
          <dl aria-live="polite" className="tag grid min-w-0 grid-cols-[auto_1fr] content-start gap-x-5 gap-y-1.5 lg:w-[30rem]">
            <dt className="text-muted">File</dt>
            <dd className="truncate normal-case tracking-normal">{file.id}</dd>
            <dt className="text-muted">Lines</dt>
            <dd className="figures">{formatNumber(file.loc)}</dd>
            <dt className="text-muted">Imports</dt>
            <dd>
              {formatNumber(file.fan_out)} out, {formatNumber(file.fan_in)} in
            </dd>
            <dt className="text-muted">Worst</dt>
            <dd>{severity ? <SeverityMark severity={severity} /> : "Nothing found"}</dd>
          </dl>
        </div>
        <div className="px-5 lg:px-7">
          <svg
            viewBox={`0 0 ${width} ${HEIGHT}`}
            preserveAspectRatio="none"
            role="img"
            aria-label={`${plural(files.length, "file")} drawn as columns. The longest has ${formatNumber(tallest)} lines.`}
            className="block h-64 w-full sm:h-[26rem]"
            onPointerMove={(event) => {
              const box = event.currentTarget.getBoundingClientRect();
              setAt(Math.min(files.length - 1, Math.max(0, Math.floor(((event.clientX - box.left) / box.width) * files.length))));
            }}
          >
            {files.map((f, i) => (
              <Column key={f.id} x={i * STEP} y={top(f.loc)} severity={worst[f.id]} active={i === at} />
            ))}
          </svg>
          <input
            type="range"
            min={0}
            max={files.length - 1}
            value={at}
            onChange={(event) => setAt(Number(event.target.value))}
            aria-label="Choose a file"
            aria-valuetext={`${file.id}, ${plural(file.loc, "line")}, ${severity ? label(severity) : "nothing found"}`}
            className="fader w-full"
          />
          <div aria-hidden className="narrow hidden text-[10px] text-muted md:flex">
            {groups.map(({ name, count }) => (
              <span key={name} style={{ width: `${(count / files.length) * 100}%` }} className="overflow-hidden text-ellipsis whitespace-nowrap border-l py-1 pl-1.5">
                {count > 9 && `${name}, ${count}`}
              </span>
            ))}
          </div>
        </div>
        <p className="border-t px-5 py-4 text-xs text-muted lg:mt-5 lg:px-7">
          {formatNumber(summary.loc)} lines of source, without the tests. A coloured top marks the worst finding in that file.
        </p>
      </div>
    </section>
  );
}

function Column({ x, y, severity, active }: { x: number; y: number; severity?: Severity; active: boolean }) {
  const middle = x + STEP / 2;
  return (
    <g>
      <path d={`M${middle} ${HEIGHT}V${y}`} stroke={active ? "var(--color-phosphor)" : "var(--color-ink)"} strokeWidth={STEP - 2.4} strokeDasharray={active ? undefined : "1.6 1.8"} opacity={active ? 1 : 0.62} />
      {severity && severity !== "info" && <rect x={x + 1.2} y={y - 9} width={STEP - 2.4} height={6} fill={`var(--color-${severity})`} />}
    </g>
  );
}
