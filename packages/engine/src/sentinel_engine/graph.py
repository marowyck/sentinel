"""File dependency graph: cycles, coupling and centrality."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

import networkx as nx

from .model import ImportKind, Module

_EXACT_CENTRALITY_LIMIT = 800
_SAMPLES = 200


@dataclass(slots=True)
class DependencyGraph:
    graph: nx.DiGraph
    cycles: list[list[str]]
    centrality: dict[str, float]
    externals: Counter[str] = field(default_factory=Counter)

    def fan_in(self, path: str) -> int:
        return self.graph.in_degree(path)

    def fan_out(self, path: str) -> int:
        return self.graph.out_degree(path)

    def to_dict(self) -> dict[str, Any]:
        cyclic = {path for cycle in self.cycles for path in cycle}
        nodes = [
            {
                "id": path,
                "language": data["language"],
                "directory": PurePosixPath(path).parent.as_posix(),
                "loc": data["loc"],
                "test": data["test"],
                "fan_in": self.fan_in(path),
                "fan_out": self.fan_out(path),
                "instability": self.instability(path),
                "centrality": round(self.centrality.get(path, 0.0), 5),
                "in_cycle": path in cyclic,
            }
            for path, data in self.graph.nodes(data=True)
        ]
        edges = [
            {"source": a, "target": b, "kind": data["kind"], "line": data["line"]}
            for a, b, data in self.graph.edges(data=True)
        ]
        return {
            "nodes": nodes,
            "edges": edges,
            "cycles": self.cycles,
            "externals": [{"name": n, "importers": c} for n, c in self.externals.most_common()],
        }

    def instability(self, path: str) -> float | None:
        """Martin's instability, Ce / (Ca + Ce). Undefined for isolated files."""
        total = self.fan_in(path) + self.fan_out(path)
        return round(self.fan_out(path) / total, 2) if total else None


def build(modules: Sequence[Module]) -> DependencyGraph:
    graph = nx.DiGraph()
    externals: Counter[str] = Counter()
    for module in modules:
        graph.add_node(module.path, language=module.language, loc=module.loc, test=module.is_test)
    for module in modules:
        externals.update({i.package for i in module.imports if i.package})
        for item in module.imports:
            for target in item.resolved:
                if target != module.path and target in graph:
                    _add_edge(graph, module.path, target, item.kind, item.line)
    return DependencyGraph(graph, _cycles(graph), _centrality(graph), externals)


_STRENGTH = {ImportKind.TYPE: 0, ImportKind.LAZY: 1, ImportKind.STATIC: 2}


def _add_edge(graph: nx.DiGraph, a: str, b: str, kind: ImportKind, line: int) -> None:
    """Several imports between two files collapse into the strongest one."""
    current = graph.get_edge_data(a, b)
    if current is None or _STRENGTH[kind] > _STRENGTH[current["kind"]]:
        graph.add_edge(a, b, kind=kind, line=line)


def _cycles(graph: nx.DiGraph) -> list[list[str]]:
    """One shortest cycle per strongly connected component of load-time imports."""
    runtime = nx.DiGraph()
    runtime.add_edges_from(
        (a, b) for a, b, kind in graph.edges(data="kind") if kind == ImportKind.STATIC
    )
    cycles = []
    for component in nx.strongly_connected_components(runtime):
        if len(component) > 1:
            cycles.append(_shortest_cycle(runtime.subgraph(component)))
    return sorted(cycles, key=lambda c: (len(c), c))


def _shortest_cycle(component: nx.DiGraph) -> list[str]:
    best: list[str] | None = None
    for start in sorted(component)[:_SAMPLES]:
        for successor in component.successors(start):
            path = nx.shortest_path(component, successor, start)
            if best is None or len(path) < len(best):
                best = [start, *path[:-1]]
    return best or sorted(component)


def _centrality(graph: nx.DiGraph) -> dict[str, float]:
    if len(graph) <= _EXACT_CENTRALITY_LIMIT:
        return nx.betweenness_centrality(graph)
    return nx.betweenness_centrality(graph, k=_SAMPLES, seed=7)
