"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import { buildView } from "@/lib/graph";
import { selfScan } from "@/lib/self-scan";
import { formatNumber, plural } from "@/lib/utils";
import { Device } from "../ui/device";
import { Loading } from "../ui/panel";
import { Heading, Section } from "./section";

const GraphCanvas = dynamic(() => import("../app/graph-canvas").then((m) => m.GraphCanvas), {
  ssr: false,
  loading: () => <Loading label="Loading the graph" />,
});
const FOLDER = "packages/engine/src/";

/** The engine alone: small enough to read, and the part that everything else depends on. */
const nodes = selfScan.graph.nodes.filter((n) => n.id.startsWith(FOLDER) && n.fan_in + n.fan_out > 0);
const inside = new Set(nodes.map((n) => n.id));
const graph = {
  ...selfScan.graph,
  nodes,
  edges: selfScan.graph.edges.filter((e) => inside.has(e.source) && inside.has(e.target)),
  cycles: selfScan.graph.cycles.filter((cycle) => cycle.every((id) => inside.has(id))),
};

export function GraphSection() {
  const [selected, setSelected] = useState<string | null>(null);
  const view = useMemo(
    () => buildView(graph, { mode: "files", search: "", tests: false, cyclesOnly: false, kinds: ["static", "type", "lazy"], focus: null }),
    [],
  );
  const uses = view.edges.filter((e) => e.source === selected);
  const usedBy = view.edges.filter((e) => e.target === selected);
  return (
    <Section id="graph" name="Dependency graph" note="packages/engine">
      <Heading text="The files of the analysis engine and the imports between them. Drag to move around, and select a file to see what depends on it.">
        See what breaks before you touch it.
      </Heading>
      <Device name="Imports" note={plural(view.edges.length, "import")} className="mt-14">
        <div className="h-96 sm:h-[36rem]">
          <GraphCanvas view={view} selected={selected} onSelect={setSelected} embedded />
        </div>
        <p aria-live="polite" className="min-h-12 border-t bg-panel px-5 py-3 text-xs">
          {selected
            ? `${selected.slice(FOLDER.length)} uses ${plural(uses.length, "file")} and is used by ${formatNumber(usedBy.length)}.`
            : graph.cycles.length === 0
              ? "No import cycles in the engine."
              : `${plural(graph.cycles.length, "import cycle")} in the engine, drawn in orange.`}
        </p>
      </Device>
    </Section>
  );
}
