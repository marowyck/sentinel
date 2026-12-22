"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { buildView, type GraphFilter } from "@/lib/graph";
import type { Analysis, EdgeKind, Graph, Repository } from "@/lib/types";
import { formatNumber, plural } from "@/lib/utils";
import { Bars } from "../charts/bars";
import { Button } from "../ui/button";
import { Check, Input, Select } from "../ui/field";
import { Empty, Failure, Loading, PageHeader, Panel, Stat, StatRow } from "../ui/panel";
import { AnalysisLine, WithAnalysis } from "./repository";

const GraphCanvas = dynamic(() => import("./graph-canvas").then((m) => m.GraphCanvas), {
  ssr: false,
  loading: () => <Loading label="Loading the graph" />,
});

/** Above this, single files are unreadable, so folders are the starting point. */
const MANY_FILES = 80;
const MAX_DRAWN = 400;
const KINDS: { kind: EdgeKind; text: string }[] = [
  { kind: "static", text: "Imports" },
  { kind: "type", text: "Type only" },
  { kind: "lazy", text: "Lazy" },
];

export function GraphPage() {
  return <WithAnalysis>{(repository, analysis) => <GraphView key={analysis.id} repository={repository} analysis={analysis} />}</WithAnalysis>;
}

function GraphView({ repository, analysis }: { repository: Repository; analysis: Analysis }) {
  const { data: graph, error, mutate } = useApi<Graph>(`/analyses/${analysis.id}/graph`);
  if (error) return <Failure message={error.message} onRetry={() => mutate()} />;
  if (!graph) return <Loading />;
  return (
    <div className="space-y-6">
      <PageHeader title="Dependency graph" description={<AnalysisLine repository={repository} analysis={analysis} />} />
      {graph.nodes.length === 0 ? (
        <Panel>
          <Empty title="No source files to connect">
            <p>The graph covers TypeScript, JavaScript and Python files.</p>
          </Empty>
        </Panel>
      ) : (
        <Explorer graph={graph} repository={repository} />
      )}
    </div>
  );
}

function Explorer({ graph, repository }: { graph: Graph; repository: Repository }) {
  const [filter, setFilter] = useState<GraphFilter>({
    mode: graph.nodes.length > MANY_FILES ? "folders" : "files",
    search: "",
    tests: false,
    cyclesOnly: false,
    kinds: ["static", "type", "lazy"],
    focus: null,
  });
  const [selected, setSelected] = useState<string | null>(null);
  const view = useMemo(() => buildView(graph, filter), [graph, filter]);
  const update = (change: Partial<GraphFilter>) => {
    setFilter({ ...filter, ...change });
    if (!("focus" in change)) setSelected(null);
  };
  const central = [...graph.nodes].filter((n) => !n.test).sort((a, b) => b.fan_in - a.fan_in).filter((n) => n.fan_in > 0).slice(0, 8);

  return (
    <>
      <StatRow className="grid-cols-2 md:grid-cols-4">
        <Stat label="Files" value={formatNumber(graph.nodes.length)} />
        <Stat label="Internal imports" value={formatNumber(graph.edges.length)} />
        <Stat label="Import cycles" value={formatNumber(graph.cycles.length)} />
        <Stat label="External packages" value={formatNumber(graph.externals.length)} />
      </StatRow>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <Panel flush className="min-w-0">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3 border-b p-3">
            <Input
              type="search"
              aria-label="Find a file or folder"
              placeholder="Find a file"
              className="w-44"
              value={filter.search}
              onChange={(e) => update({ search: e.target.value, focus: null })}
            />
            <Select aria-label="Level" className="w-32" value={filter.mode} onChange={(e) => update({ mode: e.target.value as GraphFilter["mode"], focus: null })}>
              <option value="files">Files</option>
              <option value="folders">Folders</option>
            </Select>
            {KINDS.map(({ kind, text }) => (
              <Check
                key={kind}
                label={text}
                checked={filter.kinds.includes(kind)}
                onChange={(e) => update({ kinds: e.target.checked ? [...filter.kinds, kind] : filter.kinds.filter((k) => k !== kind) })}
              />
            ))}
            <Check label="Tests" checked={filter.tests} onChange={(e) => update({ tests: e.target.checked })} />
            <Check label="Cycles only" checked={filter.cyclesOnly} onChange={(e) => update({ cyclesOnly: e.target.checked, focus: null })} />
            {filter.focus && (
              <Button size="sm" onClick={() => update({ focus: null })}>
                Show everything
              </Button>
            )}
          </div>
          <div className="h-[65vh] min-h-96">
            {view.nodes.length === 0 ? (
              <Empty title={filter.cyclesOnly && graph.cycles.length === 0 ? "No import cycles" : "Nothing matches"} />
            ) : view.nodes.length > MAX_DRAWN ? (
              <Empty title={`${formatNumber(view.nodes.length)} files are too many to read at once`}>
                <p>Switch to folders, or search for a file to see its neighbours.</p>
              </Empty>
            ) : (
              <GraphCanvas view={view} selected={selected} onSelect={setSelected} />
            )}
          </div>
          <p className="border-t px-4 py-2 text-[11px] text-muted">
            Orange marks import cycles. Dotted lines are type-only imports and dashed lines are lazy ones.
          </p>
        </Panel>
        <div className="space-y-6">
          {selected ? (
            <Selection id={selected} graph={graph} mode={filter.mode} repository={repository} focused={filter.focus === selected} onFocus={() => update({ focus: selected, search: "" })} />
          ) : (
            <Panel title="Most imported files">
              {central.length ? (
                <Bars unit="importers" items={central.map((n) => ({ key: n.id, label: n.id, value: n.fan_in }))} />
              ) : (
                <p className="text-muted">No file imports another one.</p>
              )}
            </Panel>
          )}
          <Panel title="Import cycles">
            {graph.cycles.length === 0 ? (
              <p className="text-muted">None found.</p>
            ) : (
              <ol className="space-y-3 text-xs">
                {graph.cycles.slice(0, 20).map((cycle) => (
                  <li key={cycle.join()} className="border-l-2 border-high pl-3">
                    <p>{plural(cycle.length, "file")}</p>
                    <p className="narrow break-all text-muted">{cycle.slice(0, 6).join(", ")}{cycle.length > 6 && ` and ${cycle.length - 6} more`}</p>
                  </li>
                ))}
              </ol>
            )}
          </Panel>
        </div>
      </div>
    </>
  );
}

function Selection({
  id,
  graph,
  mode,
  repository,
  focused,
  onFocus,
}: {
  id: string;
  graph: Graph;
  mode: GraphFilter["mode"];
  repository: Repository;
  focused: boolean;
  onFocus: () => void;
}) {
  const node = mode === "files" ? graph.nodes.find((n) => n.id === id) : undefined;
  const members = new Set(graph.nodes.filter((n) => (mode === "files" ? n.id === id : (n.directory || "(root)") === id)).map((n) => n.id));
  const imports = new Set(graph.edges.filter((e) => members.has(e.source) && !members.has(e.target)).map((e) => e.target));
  const importers = new Set(graph.edges.filter((e) => members.has(e.target) && !members.has(e.source)).map((e) => e.source));
  return (
    <Panel title="Selected">
      <p className="narrow break-all">{id}</p>
      <dl className="narrow mt-3 space-y-1.5 text-xs">
        <Row name="Files" value={formatNumber(members.size)} />
        <Row name="Used by" value={formatNumber(importers.size)} />
        <Row name="Uses" value={formatNumber(imports.size)} />
        {node && <Row name="Lines" value={formatNumber(node.loc)} />}
        {node && <Row name="Instability" value={node.instability === null ? "n/a" : node.instability.toFixed(2)} />}
        {node?.in_cycle && <Row name="In a cycle" value="Yes" />}
      </dl>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button size="sm" disabled={focused} onClick={onFocus}>
          Show only its neighbours
        </Button>
        {node && (
          <Button size="sm" asChild>
            <Link href={`/findings?repo=${repository.id}&status=all&path=${encodeURIComponent(id)}`}>Findings</Link>
          </Button>
        )}
      </div>
      {[["Used by", importers] as const, ["Uses", imports] as const].map(
        ([title, files]) =>
          files.size > 0 && (
            <details key={title} className="mt-4 text-xs" open={files.size <= 8}>
              <summary>
                {title} {files.size}
              </summary>
              <ul className="narrow mt-2 max-h-52 space-y-1 overflow-y-auto text-muted">
                {[...files].sort().map((file) => (
                  <li key={file} className="break-all">
                    {file}
                  </li>
                ))}
              </ul>
            </details>
          ),
      )}
    </Panel>
  );
}

function Row({ name, value }: { name: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted">{name}</dt>
      <dd className="figures">{value}</dd>
    </div>
  );
}
