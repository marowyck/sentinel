/** What the instrument shows at each step. All of it is Sentinel's analysis of itself. */

import { selfScan } from "@/lib/self-scan";
import { formatNumber, plural } from "@/lib/utils";
import { ScoreDial } from "../charts/score";
import { Globe } from "../micro/globe";
import { Led } from "../ui/device";
import { OriginMark, SeverityIcon } from "../ui/marks";

const { graph, worst, examples, tools, score } = selfScan;
const longest = graph.nodes.filter((f) => !f.test).sort((a, b) => b.loc - a.loc).slice(0, 24);
const index = new Map(graph.nodes.map((node, i) => [node.id, i]));
const points = graph.nodes.map(({ id }) => ({ id, severity: worst[id] ?? null }));
const lines = graph.edges.map((e): [number, number] => [index.get(e.source)!, index.get(e.target)!]);
const measured = examples[0];

const COVERS: Record<string, string> = {
  gitleaks: "Passwords, keys and tokens",
  "osv-scanner": "Known vulnerabilities in dependencies",
  semgrep: "Dangerous patterns, such as injection",
};

function Files() {
  return (
    <ul className="narrow h-full overflow-hidden px-5 py-4 text-xs leading-[1.95]">
      {longest.map((file) => (
        <li key={file.id} className="flex items-baseline gap-3">
          <span className="truncate">{file.id}</span>
          <span aria-hidden className="min-w-6 flex-1 border-b border-dotted border-edge" />
          <span className="figures text-muted">{file.loc}</span>
        </li>
      ))}
    </ul>
  );
}

function Measure() {
  if (!measured) return null;
  return (
    <div className="flex h-full flex-col">
      <pre aria-label={`Source of ${measured.path}`} className="narrow min-h-0 flex-1 overflow-hidden px-5 py-4 text-xs leading-7">
        {measured.lines.map((line, i) => (
          <span key={i} className="block truncate">
            <span className="figures mr-5 inline-block w-8 select-none text-right text-muted">{measured.start_line + i}</span>
            {line}
          </span>
        ))}
      </pre>
      <p className="border-t px-5 py-4">{measured.message.replaceAll("`", "")}</p>
    </div>
  );
}

function Imports() {
  return <Globe nodes={points} edges={lines} className="size-full" label={`${plural(points.length, "file")} and ${plural(lines.length, "import")} on a sphere`} />;
}

function Rules() {
  return (
    <ul className="grid h-full auto-rows-fr divide-y overflow-hidden">
      {examples.map((finding) => (
        <li key={finding.rule_id} className="grid grid-cols-[auto_1fr] content-center gap-x-4 px-5 py-2">
          <SeverityIcon severity={finding.severity} className="mt-1" />
          <div className="min-w-0">
            <p className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
              {finding.title}
              <OriginMark origin={finding.origin} />
            </p>
            <p className="mt-1.5 text-xs text-muted">{finding.message.replaceAll("`", "")}</p>
            <p className="narrow mt-1 truncate text-xs text-muted">
              {finding.path}:{finding.start_line}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

function Scanners() {
  return (
    <ul className="grid h-full grid-rows-3 divide-y">
      {tools.map((tool) => {
        const ran = tool.status === "completed";
        return (
          <li key={tool.tool} className="grid grid-cols-[1fr_auto] items-center gap-6 px-6">
            <div className="min-w-0">
              <p className="flex items-center gap-3">
                <Led on={ran} />
                {tool.tool} <span className="narrow text-xs text-muted">{tool.version}</span>
              </p>
              <p className="mt-1.5 text-xs text-muted">{ran ? COVERS[tool.tool] : `Did not run: ${tool.reason}`}</p>
            </div>
            <p className="text-right">
              <span className="dot block text-6xl leading-none">{ran ? formatNumber(tool.findings) : "--"}</span>
              <span className="text-xs text-muted">matches</span>
            </p>
          </li>
        );
      })}
    </ul>
  );
}

function Total() {
  return (
    <div className="grid h-full place-items-center p-6">
      <ScoreDial score={score} className="w-full max-w-sm" />
    </div>
  );
}

export const SCREENS = [Files, Measure, Imports, Rules, Scanners, Total];
