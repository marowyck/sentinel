"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import { buildView } from "@/lib/graph";
import { selfScan } from "@/lib/self-scan";
import { formatNumber, plural } from "@/lib/utils";
import { Loading } from "../ui/panel";
import { Heading, Section } from "./section";

const GraphCanvas = dynamic(() => import("../app/graph-canvas").then((m) => m.GraphCanvas), {
  ssr: false,
  loading: () => <Loading label="Loading the graph" />,
});
const { graph } = selfScan;

export function GraphSection() {
  const [selected, setSelected] = useState<string | null>(null);
  const view = useMemo(
    () => buildView(graph, { mode: "folders", search: "", tests: false, cyclesOnly: false, kinds: ["static", "type", "lazy"], focus: null }),
    [],
  );
  const uses = view.edges.filter((e) => e.source === selected);
  const usedBy = view.edges.filter((e) => e.target === selected);
  return (
    <Section id="graph">
      <Heading text="Folders of this repository and the imports between them. Drag to move around, and select a folder to see what depends on it.">
        See what breaks before you touch it.
      </Heading>
      <div className="mt-14 border">
        <div className="h-[34rem]">
          <GraphCanvas view={view} selected={selected} onSelect={setSelected} embedded />
        </div>
        <p aria-live="polite" className="min-h-12 border-t bg-panel px-5 py-3 text-xs">
          {selected
            ? `${selected} uses ${plural(uses.length, "folder")} and is used by ${formatNumber(usedBy.length)}.`
            : graph.cycles.length === 0
              ? "No import cycles in this commit."
              : `${plural(graph.cycles.length, "import cycle")} in this commit, drawn in orange.`}
        </p>
      </div>
    </Section>
  );
}
