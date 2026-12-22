"use client";

import { useMemo, useState } from "react";
import { selfScan } from "@/lib/self-scan";
import { SEVERITIES, type Severity } from "@/lib/types";
import { formatNumber, label, plural } from "@/lib/utils";
import { Globe } from "../micro/globe";
import { Device, Key } from "../ui/device";
import { SeverityIcon } from "../ui/marks";
import { Sight } from "./sight";

const { graph, worst, summary, severity, score } = selfScan;
const index = new Map(graph.nodes.map((node, i) => [node.id, i]));
const edges = graph.edges.map((e): [number, number] => [index.get(e.source)!, index.get(e.target)!]);

const READINGS = [
  ["Files", formatNumber(summary.analysed_files)],
  ["Imports", formatNumber(edges.length)],
  ["Cycles", formatNumber(summary.cycles)],
  ["Score", String(score.value ?? "n/a")],
];

/** Sentinel's own import graph on a hand-held screen. The keys light up one severity. */
export function Instrument({ className }: { className?: string }) {
  const [only, setOnly] = useState<Severity | null>(null);
  const nodes = useMemo(
    () => graph.nodes.map(({ id }) => ({ id, severity: worst[id] && (!only || worst[id] === only) ? worst[id] : null })),
    [only],
  );
  return (
    <Device
      name="Sentinel"
      note={selfScan.engine_version}
      className={className}
      controls={
        <div role="group" aria-label="Show files whose worst finding is" className="grid grid-cols-5 gap-1.5">
          {SEVERITIES.map((name) => (
            <Key
              key={name}
              on={only === name}
              disabled={severity[name] === 0}
              onClick={() => setOnly(only === name ? null : name)}
              aria-label={`${label(name)}, ${plural(severity[name], "finding")}`}
              className="flex-col gap-1.5 px-1 py-2.5"
            >
              <SeverityIcon severity={name} />
              <span className="figures">{severity[name]}</span>
            </Key>
          ))}
        </div>
      }
    >
      <div className="relative aspect-square">
        <Sight />
        <Globe nodes={nodes} edges={edges} className="size-full" label={`Sphere with the ${graph.nodes.length} source files of Sentinel and the ${edges.length} imports between them`} />
      </div>
      <dl className="grid grid-cols-4 border-t">
        {READINGS.map(([name, value]) => (
          <div key={name} className="px-2.5 py-2">
            <dt className="tag text-[9px] text-muted">{name}</dt>
            <dd className="figures text-xs">{value}</dd>
          </div>
        ))}
      </dl>
    </Device>
  );
}
