import type { EdgeKind, Graph, GraphNode } from "./types";

export type ViewNode = {
  id: string;
  label: string;
  detail: string;
  inCycle: boolean;
  test: boolean;
  files: number;
};

export interface ViewEdge {
  source: string;
  target: string;
  count: number;
  kind: EdgeKind;
  inCycle: boolean;
}

export interface View {
  nodes: ViewNode[];
  edges: ViewEdge[];
}

export interface GraphFilter {
  mode: "files" | "folders";
  search: string;
  tests: boolean;
  cyclesOnly: boolean;
  kinds: EdgeKind[];
  focus: string | null;
}

/** What to draw for a filter. Edges between hidden nodes are dropped. */
export function buildView(graph: Graph, filter: GraphFilter): View {
  const cycleOf = new Map(graph.cycles.flatMap((cycle, i) => cycle.map((id) => [id, i] as const)));
  const nodes = graph.nodes.filter((n) => (filter.tests || !n.test) && (!filter.cyclesOnly || n.in_cycle));
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const edges = graph.edges.filter((e) => filter.kinds.includes(e.kind) && byId.has(e.source) && byId.has(e.target));
  const keyOf = (node: GraphNode) => (filter.mode === "folders" ? node.directory || "(root)" : node.id);

  const merged = new Map<string, ViewEdge>();
  for (const edge of edges) {
    const [source, target] = [keyOf(byId.get(edge.source)!), keyOf(byId.get(edge.target)!)];
    if (source === target) continue;
    const inCycle = cycleOf.has(edge.source) && cycleOf.get(edge.source) === cycleOf.get(edge.target);
    const key = JSON.stringify([source, target]);
    const existing = merged.get(key);
    if (existing) {
      existing.count += 1;
      existing.inCycle ||= inCycle;
      if (edge.kind === "static") existing.kind = "static";
    } else {
      merged.set(key, { source, target, count: 1, kind: edge.kind, inCycle });
    }
  }
  const view: View = { nodes: collect(nodes, keyOf, filter.mode), edges: [...merged.values()] };
  return narrow(view, filter);
}

function collect(nodes: GraphNode[], keyOf: (n: GraphNode) => string, mode: GraphFilter["mode"]): ViewNode[] {
  const tail = (path: string) => path.split("/").slice(-2).join("/");
  const groups = Map.groupBy(nodes, keyOf);
  return [...groups].map(([id, members]) => ({
    id,
    label: mode === "files" ? id.slice(id.lastIndexOf("/") + 1) : tail(id),
    detail: mode === "files" ? tail(members[0].directory) || "(root)" : `${members.length} ${members.length === 1 ? "file" : "files"}`,
    inCycle: members.some((m) => m.in_cycle),
    test: members.every((m) => m.test),
    files: members.length,
  }));
}

/** A focus shows a node with its direct neighbours, and a search shows matches with theirs. */
function narrow(view: View, { focus, search }: GraphFilter): View {
  const text = search.trim().toLowerCase();
  if (!focus && !text) return view;
  const roots = new Set(view.nodes.filter((n) => (focus ? n.id === focus : n.id.toLowerCase().includes(text))).map((n) => n.id));
  const edges = view.edges.filter((e) => roots.has(e.source) || roots.has(e.target));
  const kept = new Set([...roots, ...edges.flatMap((e) => [e.source, e.target])]);
  return { nodes: view.nodes.filter((n) => kept.has(n.id)), edges };
}
