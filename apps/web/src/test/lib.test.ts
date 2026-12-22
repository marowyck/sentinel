import { describe, expect, it, vi } from "vitest";
import { safeNext } from "@/components/app/auth-form";
import { trendPoints } from "@/components/app/history";
import { arrange, distribution } from "@/components/app/metrics";
import { niceCeiling } from "@/components/charts/trend";
import { api, query, rememberUser } from "@/lib/api";
import { arc, rotate, spread } from "@/lib/geometry";
import { buildView, type GraphFilter } from "@/lib/graph";
import { total } from "@/lib/score";
import { selfScan } from "@/lib/self-scan";
import type { Analysis, FileMetrics, Graph, GraphNode, User } from "@/lib/types";
import { duration, formatNumber, plural } from "@/lib/utils";

const respond = (status: number, body: unknown) => {
  const fetch = vi.fn<(path: string, options: RequestInit) => Promise<Response>>(async () => new Response(status === 204 ? null : JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetch);
  return fetch;
};

describe("api", () => {
  it("sends the CSRF token of the signed-in person", async () => {
    const fetch = respond(200, {});
    rememberUser({ csrf_token: "abc" } as User);
    await api.post("/x", { a: 1 });
    const [path, options] = fetch.mock.calls[0];
    expect(path).toBe("/api/v1/x");
    expect(options.headers).toMatchObject({ "x-csrf-token": "abc", "content-type": "application/json" });
  });

  it("lets the browser set the boundary of an upload", async () => {
    const fetch = respond(200, {});
    await api.post("/x", new FormData());
    expect(fetch.mock.calls[0][1].headers).not.toHaveProperty("content-type");
  });

  it("shows the server's explanation", async () => {
    respond(409, { detail: "Already running." });
    await expect(api.get("/x")).rejects.toMatchObject({ message: "Already running.", status: 409 });
  });

  it("names the field that failed validation", async () => {
    respond(422, { detail: [{ loc: ["body", "new_name"], msg: "Value error, is too long" }] });
    await expect(api.get("/x")).rejects.toThrow("New name: is too long");
  });

  it("explains a server that is down or unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("<html>", { status: 502 })));
    await expect(api.get("/x")).rejects.toThrow("not responding");
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("offline"))));
    await expect(api.get("/x")).rejects.toMatchObject({ status: 0 });
  });

  it("builds queries without empty values", () => {
    expect(query({ a: "", b: null, c: ["x", "y"], d: 2 })).toBe("?c=x&c=y&d=2");
    expect(query({})).toBe("");
  });
});

it("only returns people to pages of this app after sign-in", () => {
  expect(safeNext("/metrics?repo=1")).toBe("/metrics?repo=1");
  for (const bad of ["//evil.com", "/\\evil.com", "https://evil.com", "javascript:alert(1)", null]) {
    expect(safeNext(bad)).toBe("/overview");
  }
});

describe("graph view", () => {
  const node = (id: string, more: Partial<GraphNode> = {}): GraphNode => ({
    id, language: "typescript", directory: id.split("/").slice(0, -1).join("/"), loc: 1, test: false,
    fan_in: 0, fan_out: 0, instability: null, centrality: 0, in_cycle: false, ...more,
  });
  const graph: Graph = {
    nodes: [node("a/1.ts", { in_cycle: true }), node("a/2.ts"), node("b/3.ts", { in_cycle: true }), node("b/3.test.ts", { test: true })],
    edges: [
      { source: "a/1.ts", target: "b/3.ts", kind: "static", line: 1 },
      { source: "b/3.ts", target: "a/1.ts", kind: "static", line: 1 },
      { source: "a/2.ts", target: "b/3.ts", kind: "type", line: 1 },
      { source: "b/3.test.ts", target: "b/3.ts", kind: "static", line: 1 },
    ],
    cycles: [["a/1.ts", "b/3.ts"]],
    externals: [],
  };
  const all: GraphFilter = { mode: "files", search: "", tests: false, cyclesOnly: false, kinds: ["static", "type", "lazy"], focus: null };

  it("hides tests and the edges that touched them", () => {
    const view = buildView(graph, all);
    expect(view.nodes.map((n) => n.id)).toEqual(["a/1.ts", "a/2.ts", "b/3.ts"]);
    expect(view.edges).toHaveLength(3);
  });

  it("merges files into folders and keeps the strongest import", () => {
    const view = buildView(graph, { ...all, mode: "folders" });
    expect(view.nodes.map((n) => [n.id, n.files])).toEqual([["a", 2], ["b", 1]]);
    expect(view.edges.find((e) => e.source === "a")).toMatchObject({ count: 2, kind: "static", inCycle: true });
  });

  it("filters by cycle, kind, focus and search", () => {
    expect(buildView(graph, { ...all, cyclesOnly: true }).nodes).toHaveLength(2);
    expect(buildView(graph, { ...all, kinds: ["type"] }).edges).toHaveLength(1);
    expect(buildView(graph, { ...all, focus: "a/2.ts" }).nodes.map((n) => n.id)).toEqual(["a/2.ts", "b/3.ts"]);
    expect(buildView(graph, { ...all, search: "nothing" }).nodes).toEqual([]);
  });
});

describe("numbers", () => {
  it("puts every function in exactly one band", () => {
    const bands = distribution([1, 5, 6, 10, 11, 21, 51].map((cyclomatic) => ({ cyclomatic })));
    expect(bands.map((b) => b.value)).toEqual([2, 2, 1, 1, 1]);
  });

  it("keeps unknown values unknown instead of zero", () => {
    expect(formatNumber(null)).toBe("n/a");
    expect(duration(null, null)).toBe("n/a");
    expect(duration("2026-01-01T00:00:00Z", "2026-01-01T00:01:05Z")).toBe("1m 5s");
    expect(plural(1, "file")).toBe("1 file");
  });

  it("plots only completed analyses that have the measure, oldest first", () => {
    const analysis = (id: string, status: string, value: number | null) =>
      ({ id, status, finished_at: "2026-01-01T00:00:00Z", score: { value }, commit_sha: null }) as unknown as Analysis;
    const points = trendPoints([analysis("c", "completed", 80), analysis("b", "failed", 1), analysis("a", "completed", null), analysis("z", "completed", 70)], (a) => a.score.value);
    expect(points.map((p) => p.id)).toEqual(["z", "c"]);
  });

  it("sorts and searches files", () => {
    const files = [{ path: "b.ts", loc: 5 }, { path: "a.ts", loc: 9 }, { path: "x.py", loc: 7 }] as FileMetrics[];
    expect(arrange(files, "", { key: "loc", down: true }).map((f) => f.loc)).toEqual([9, 7, 5]);
    expect(arrange(files, ".TS", { key: "path", down: false }).map((f) => f.path)).toEqual(["a.ts", "b.ts"]);
  });

  it("rounds axis limits up", () => {
    expect([0, 7, 12, 130, 1000].map(niceCeiling)).toEqual([1, 10, 20, 200, 1000]);
  });
});

it("keeps globe geometry on the sphere", () => {
  const points = spread(50);
  for (const point of points) expect(Math.hypot(...rotate(point, 1, 0.4))).toBeCloseTo(1);
  const curve = arc(points[0], points[9]);
  expect(Math.hypot(...curve[0])).toBeCloseTo(1);
  expect(Math.hypot(...curve[7])).toBeGreaterThan(1.1);
});

describe("score desk", () => {
  const parts = selfScan.score.components;

  it("gives the same result as the engine for the same parts", () => {
    expect(total(parts, "none")).toEqual({ value: selfScan.score.value, grade: selfScan.score.grade });
  });

  it("leaves out what was not measured and applies the limits", () => {
    const all = parts.map((part) => ({ ...part, score: 100 as number | null }));
    expect(total(all, "high")).toEqual({ value: 79, grade: "C" });
    expect(total(all, "critical")).toEqual({ value: 59, grade: "F" });
    expect(total([{ ...all[0], score: 50 }, { ...all[1], score: null }], "none")?.value).toBe(50);
    expect(total([{ ...all[0], score: null }], "none")).toBeNull();
  });
});
