"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import type { Analysis, FileMetrics, FunctionMetrics, Repository } from "@/lib/types";
import { formatNumber, plural } from "@/lib/utils";
import { Bars } from "../charts/bars";
import { Trend } from "../charts/trend";
import { Button } from "../ui/button";
import { Input } from "../ui/field";
import { Empty, Failure, Loading, PageHeader, Panel, Stat, StatRow } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { trendPoints } from "./history";
import { AnalysisLine, WithAnalysis } from "./repository";

type SortKey = "cyclomatic" | "loc" | "maintainability" | "duplicated_lines" | "path";
interface Sort {
  key: SortKey;
  down: boolean;
}
const COLUMNS: { key: SortKey; text: string }[] = [
  { key: "path", text: "File" },
  { key: "loc", text: "Lines" },
  { key: "cyclomatic", text: "Complexity" },
  { key: "maintainability", text: "Maintainability" },
  { key: "duplicated_lines", text: "Duplicated" },
];
const PAGE = 50;

export function MetricsPage() {
  return <WithAnalysis>{(repository, analysis) => <View key={analysis.id} repository={repository} analysis={analysis} />}</WithAnalysis>;
}

function View({ repository, analysis }: { repository: Repository; analysis: Analysis }) {
  const files = useApi<FileMetrics[]>(`/analyses/${analysis.id}/files`);
  const history = useApi<Analysis[]>(`/repositories/${repository.id}/analyses`);
  if (files.error) return <Failure message={files.error.message} onRetry={() => files.mutate()} />;
  if (!files.data) return <Loading />;
  const { summary, thresholds } = analysis;
  // Tests are left out, as in the totals above.
  const functions = files.data
    .filter((file) => !file.test)
    .flatMap((file) => file.functions.map((f) => ({ ...f, path: file.path })))
    .sort((a, b) => b.cognitive - a.cognitive);

  return (
    <div className="space-y-6">
      <PageHeader title="Metrics" description={<AnalysisLine repository={repository} analysis={analysis} />} />
      <StatRow className="grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Lines of code" value={formatNumber(summary.loc)} />
        <Stat label="Functions" value={formatNumber(summary.functions)} />
        <Stat label="Classes" value={formatNumber(summary.classes)} />
        <Stat label="Cyclomatic, average" value={formatNumber(summary.average_cyclomatic, 1)} />
        <Stat label="Cognitive, average" value={formatNumber(summary.average_cognitive, 1)} />
        <Stat label="Duplicated" value={`${summary.duplicated_percent ?? 0}%`} />
      </StatRow>
      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title="Cyclomatic complexity" aside={`Limit ${thresholds.cyclomatic ?? "n/a"}`}>
          <Distribution functions={functions} />
        </Panel>
        <Panel title="Hardest functions to follow" aside={`Cognitive limit ${thresholds.cognitive ?? "n/a"}`}>
          {functions.length === 0 ? (
            <p className="text-muted">No functions found.</p>
          ) : (
            <Bars
              unit="cognitive complexity"
              items={functions.slice(0, 8).map((f) => ({
                key: `${f.path}:${f.line}:${f.name}`,
                label: `${f.path.slice(f.path.lastIndexOf("/") + 1)}:${f.line} ${f.name}`,
                value: f.cognitive,
                href: `/findings?repo=${repository.id}&status=all&path=${encodeURIComponent(f.path)}`,
              }))}
            />
          )}
        </Panel>
        <Panel title="Lines of code over time">
          <Trend name="Lines of code" points={trendPoints(history.data ?? [], (a) => a.summary.loc)} />
        </Panel>
        <Panel title="Average complexity over time">
          <Trend name="Average cyclomatic complexity" points={trendPoints(history.data ?? [], (a) => a.summary.average_cyclomatic)} />
        </Panel>
      </div>
      <Files files={files.data} repository={repository} />
    </div>
  );
}

const BINS = [
  { text: "1 to 5", max: 5 },
  { text: "6 to 10", max: 10 },
  { text: "11 to 20", max: 20 },
  { text: "21 to 50", max: 50 },
  { text: "Over 50", max: Infinity },
];

export function distribution(functions: Pick<FunctionMetrics, "cyclomatic">[]) {
  return BINS.map(({ text, max }, i) => ({
    key: text,
    label: text,
    value: functions.filter((f) => f.cyclomatic <= max && f.cyclomatic > (BINS[i - 1]?.max ?? 0)).length,
  }));
}

function Distribution({ functions }: { functions: FunctionMetrics[] }) {
  if (functions.length === 0) return <p className="text-muted">No functions found.</p>;
  return (
    <>
      <Bars unit="functions" items={distribution(functions)} />
      <p className="mt-4 text-xs text-muted">{plural(functions.length, "function")} by number of independent paths</p>
    </>
  );
}

export function arrange(files: FileMetrics[], search: string, sort: Sort): FileMetrics[] {
  const text = search.trim().toLowerCase();
  const direction = sort.down ? -1 : 1;
  const compare = (a: FileMetrics, b: FileMetrics) =>
    sort.key === "path" ? a.path.localeCompare(b.path) : a[sort.key] - b[sort.key];
  return files.filter((f) => f.path.toLowerCase().includes(text)).sort((a, b) => direction * compare(a, b));
}

/** Worst first: high numbers are bad, except for maintainability. */
const startsDown = (key: SortKey) => key !== "path" && key !== "maintainability";

function SortHeader({ column, text, sort, onSort }: { column: SortKey; text: string; sort: Sort; onSort: (sort: Sort) => void }) {
  const active = sort.key === column;
  const order = sort.down ? "descending" : "ascending";
  return (
    <th scope="col" aria-sort={active ? order : undefined} className={column === "path" ? "text-left" : "text-right"}>
      <button
        type="button"
        className="whitespace-nowrap px-4 py-2.5 font-normal text-muted hover:text-ink"
        onClick={() => onSort({ key: column, down: active ? !sort.down : startsDown(column) })}
      >
        {text}
        {active && <span aria-hidden>{sort.down ? " ↓" : " ↑"}</span>}
      </button>
    </th>
  );
}

function FileRow({ file, repository }: { file: FileMetrics; repository: Repository }) {
  return (
    <tr className="hover:bg-raised">
      <Td className="min-w-64 break-all">
        <Link href={`/findings?repo=${repository.id}&status=all&path=${encodeURIComponent(file.path)}`} className="underline-offset-4 hover:underline">
          {file.path}
        </Link>
        {file.test && <span className="text-muted"> test</span>}
      </Td>
      <Td right>{formatNumber(file.loc)}</Td>
      <Td right>{formatNumber(file.cyclomatic)}</Td>
      <Td right>{Math.round(file.maintainability)}</Td>
      <Td right>{formatNumber(file.duplicated_lines)}</Td>
      <Td right>{file.coverage === null ? "n/a" : `${file.coverage}%`}</Td>
    </tr>
  );
}

function Files({ files, repository }: { files: FileMetrics[]; repository: Repository }) {
  const [sort, setSort] = useState<Sort>({ key: "cyclomatic", down: true });
  const [search, setSearch] = useState("");
  const [shown, setShown] = useState(PAGE);
  const rows = useMemo(() => arrange(files, search, sort), [files, search, sort]);

  return (
    <Panel
      title="Files"
      aside={<Input type="search" aria-label="Find a file" placeholder="Find a file" className="h-8 w-52" value={search} onChange={(e) => setSearch(e.target.value)} />}
      flush
    >
      {rows.length === 0 ? (
        <Empty title={files.length ? "No file matches" : "No source files"} />
      ) : (
        <Table label="Files">
          <thead>
            <tr>
              {COLUMNS.map(({ key, text }) => (
                <SortHeader key={key} column={key} text={text} sort={sort} onSort={setSort} />
              ))}
              <Th right>Coverage</Th>
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, shown).map((file) => (
              <FileRow key={file.path} file={file} repository={repository} />
            ))}
          </tbody>
        </Table>
      )}
      {rows.length > shown && (
        <div className="border-t p-3">
          <Button size="sm" onClick={() => setShown(shown + PAGE)}>
            Show {Math.min(PAGE, rows.length - shown)} more of {formatNumber(rows.length)}
          </Button>
        </div>
      )}
    </Panel>
  );
}
