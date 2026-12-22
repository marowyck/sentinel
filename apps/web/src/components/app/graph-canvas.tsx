"use client";

import "@xyflow/react/dist/style.css";
import { Background, Controls, type Edge, Handle, MarkerType, type Node, type NodeProps, Position, ReactFlow, ReactFlowProvider, useReactFlow } from "@xyflow/react";
import { useEffect, useState } from "react";
import type { View, ViewNode } from "@/lib/graph";
import { cn } from "@/lib/utils";
import { Loading } from "../ui/panel";

const NODE = { width: 190, height: 46 };
/** Embedded graphs stay readable and may start cropped. */
const FIT = { full: { padding: "32px", maxZoom: 1.2 }, embedded: { padding: "12px", minZoom: 0.8 } } as const;
type FlowNode = Node<ViewNode, "module">;

const nodeTypes = { module: ModuleNode };

function ModuleNode({ data, selected }: NodeProps<FlowNode>) {
  return (
    <div
      className={cn(
        "narrow flex h-[46px] w-[190px] flex-col justify-center border bg-panel px-3 leading-tight",
        data.inCycle ? "border-high" : "border-edge",
        data.test && "border-dashed",
        selected && "bg-ink text-ground",
      )}
    >
      <Handle type="target" position={Position.Left} className="!size-1.5 !min-w-0 !rounded-none !border-0 !bg-edge" />
      <span className="truncate text-[11px]">{data.label}</span>
      <span className={cn("truncate text-[10px]", selected ? "text-ground/75" : "text-muted")}>{data.detail}</span>
      <Handle type="source" position={Position.Right} className="!size-1.5 !min-w-0 !rounded-none !border-0 !bg-edge" />
    </div>
  );
}

export async function layout(view: View): Promise<{ nodes: FlowNode[]; edges: Edge[] }> {
  const { default: Elk } = await import("elkjs/lib/elk.bundled.js");
  const result = await new Elk().layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "RIGHT",
      "elk.layered.spacing.nodeNodeBetweenLayers": "70",
      "elk.spacing.nodeNode": "16",
      "elk.separateConnectedComponents": "true",
    },
    children: view.nodes.map((n) => ({ id: n.id, ...NODE })),
    edges: view.edges.map((e, i) => ({ id: String(i), sources: [e.source], targets: [e.target] })),
  });
  const data = new Map(view.nodes.map((n) => [n.id, n]));
  return {
    nodes: (result.children ?? []).map((n) => ({
      id: n.id,
      type: "module",
      ...NODE, // known sizes, so the first fit does not wait for a measurement
      position: { x: n.x ?? 0, y: n.y ?? 0 },
      data: data.get(n.id)!,
      ariaLabel: `${n.id}${data.get(n.id)!.inCycle ? ", in a cycle" : ""}`,
    })),
    edges: view.edges.map((e, i) => {
      const color = e.inCycle ? "var(--color-high)" : "var(--color-edge)";
      return {
        id: String(i),
        source: e.source,
        target: e.target,
        label: e.count > 1 ? String(e.count) : undefined,
        labelStyle: { fill: "var(--color-ink)", fontSize: 10 },
        labelBgStyle: { fill: "var(--color-ground)" },
        style: { stroke: color, strokeDasharray: e.kind === "static" ? undefined : e.kind === "type" ? "2 3" : "7 4" },
        markerEnd: { type: MarkerType.ArrowClosed, color },
        focusable: false,
      };
    }),
  };
}

interface GraphCanvasProps {
  view: View;
  selected: string | null;
  onSelect: (id: string | null) => void;
  /** On the landing page the wheel has to keep scrolling the page. */
  embedded?: boolean;
}

export function GraphCanvas(props: GraphCanvasProps) {
  return (
    <ReactFlowProvider>
      <Canvas {...props} />
    </ReactFlowProvider>
  );
}

function Canvas({ view, selected, onSelect, embedded }: GraphCanvasProps) {
  const [placed, setPlaced] = useState<{ nodes: FlowNode[]; edges: Edge[] } | null>(null);
  const { fitView } = useReactFlow();

  useEffect(() => {
    let current = true;
    void layout(view).then((next) => {
      if (!current) return;
      setPlaced(next);
      requestAnimationFrame(() => void fitView(FIT[embedded ? "embedded" : "full"]));
    });
    return () => {
      current = false;
    };
  }, [view, fitView, embedded]);

  if (!placed) return <Loading label="Arranging the graph" />;
  return (
    <ReactFlow
      nodes={placed.nodes.map((n) => ({ ...n, selected: n.id === selected }))}
      edges={placed.edges}
      nodeTypes={nodeTypes}
      onNodeClick={(_, node) => onSelect(node.id === selected ? null : node.id)}
      onNodesChange={(changes) => {
        // Keyboard selection arrives here, not as a click.
        const change = changes.getByType("select").find((c) => c.selected);
        if (change) onSelect(change.id);
      }}
      onPaneClick={() => onSelect(null)}
      nodesDraggable={false}
      nodesConnectable={false}
      deleteKeyCode={null}
      zoomOnScroll={!embedded}
      preventScrolling={!embedded}
      minZoom={0.05}
      maxZoom={2}
      fitView
      fitViewOptions={FIT[embedded ? "embedded" : "full"]}
      onlyRenderVisibleElements={view.nodes.length > 150}
    >
      <Background color="var(--color-line)" gap={24} size={1} />
      <Controls showInteractive={false} />
    </ReactFlow>
  );
}
