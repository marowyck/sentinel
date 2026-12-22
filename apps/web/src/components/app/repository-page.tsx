"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi } from "@/lib/api";
import type { Analysis, Inventory, Repository } from "@/lib/types";
import { formatDate, formatNumber, plural, shortCommit } from "@/lib/utils";
import { Bars, SeverityBars } from "../charts/bars";
import { ScoreDial, ScoreTable } from "../charts/score";
import { Trend } from "../charts/trend";
import { Button } from "../ui/button";
import { Empty, Failure, Loading, PageHeader, Panel, Stat, StatRow } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { PartialNotice, RunningAnalysis, StoppedAnalysis } from "./analysis-status";
import { trendPoints } from "./history";
import { RepositorySettings } from "./repository-settings";

const FORMATS = [
  ["pdf", "PDF"],
  ["html", "HTML"],
  ["md", "Markdown"],
  ["json", "JSON"],
] as const;

export function RepositoryPage({ id }: { id: string }) {
  const poll = { refreshInterval: (data?: Repository) => (data?.active_analysis ? 1500 : 0) };
  const { data: repository, error, mutate } = useApi<Repository>(`/repositories/${id}`, poll);
  const latest = repository?.latest_analysis;
  // The query string only changes the cache key, so the history reloads when an analysis starts or ends.
  const history = useApi<Analysis[]>(repository ? `/repositories/${id}/analyses?after=${latest?.id ?? ""}${repository.active_analysis?.status ?? ""}` : null);
  if (error) return <Failure message={error.message} onRetry={() => mutate()} />;
  if (!repository) return <Loading />;
  const newest = history.data?.[0];
  const stopped = !repository.active_analysis && (newest?.status === "failed" || newest?.status === "cancelled") ? newest : null;

  return (
    <div className="space-y-6">
      <PageHeader literal
        title={repository.name}
        description={
          repository.url ? (
            <a href={repository.url} target="_blank" rel="noreferrer noopener" className="break-all underline underline-offset-4">
              {repository.url}
            </a>
          ) : (
            "Uploaded source"
          )
        }
      >
        <AnalyseButton repository={repository} />
      </PageHeader>
      {repository.active_analysis && <RunningAnalysis analysis={repository.active_analysis} />}
      {stopped && <StoppedAnalysis analysis={stopped} />}
      {latest ? (
        <Results repository={repository} analysis={latest} history={history.data ?? []} />
      ) : (
        !repository.active_analysis && !stopped && <Empty title="No results yet" />
      )}
      <RepositorySettings key={repository.id} repository={repository} onChange={mutate} />
    </div>
  );
}

function AnalyseButton({ repository }: { repository: Repository }) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  async function start(file?: File) {
    setBusy(true);
    try {
      if (file) {
        const body = new FormData();
        body.set("file", file);
        await api.post(`/repositories/${repository.id}/upload`, body);
      } else {
        await api.post(`/repositories/${repository.id}/analyses`);
      }
      await refresh("/repositories", "/overview");
      router.refresh();
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  const upload = repository.source === "upload";
  return (
    <>
      {upload && (
        <input
          ref={input}
          type="file"
          accept=".zip,application/zip"
          className="hidden"
          aria-label="New version as a ZIP file"
          onChange={(e) => e.target.files?.[0] && start(e.target.files[0])}
        />
      )}
      <Button
        variant="primary"
        busy={busy}
        disabled={Boolean(repository.active_analysis)}
        onClick={() => (upload ? input.current?.click() : start())}
      >
        {upload ? "Upload new version" : "Analyse again"}
      </Button>
    </>
  );
}

function Results({ repository, analysis, history }: { repository: Repository; analysis: Analysis; history: Analysis[] }) {
  const { data: inventory } = useApi<Inventory>(`/analyses/${analysis.id}/inventory`);
  const { summary, counts } = analysis;
  return (
    <>
      <PartialNotice analysis={analysis} />
      <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Panel title="Health score">
          <ScoreDial score={analysis.score} className="mx-auto max-w-56" />
          <p className="mt-3 text-center text-xs text-muted">
            {shortCommit(analysis.commit_sha)}, {formatDate(analysis.finished_at)}
          </p>
        </Panel>
        <Panel title="How the score is made" aside={<Link href="/#score" className="underline underline-offset-4">Method</Link>}>
          <ScoreTable score={analysis.score} />
        </Panel>
      </div>
      <StatRow className="grid-cols-2 md:grid-cols-4">
        <Stat label="Lines of code" value={formatNumber(summary.loc)} note={plural(summary.source_files ?? 0, "source file")} />
        <Stat label="Average complexity" value={formatNumber(summary.average_cyclomatic, 1)} note={`Highest ${summary.max_cyclomatic ?? 0}`} />
        <Stat label="Duplicated lines" value={`${summary.duplicated_percent ?? 0}%`} />
        <Stat
          label="Test coverage"
          value={summary.coverage_percent == null ? "n/a" : `${summary.coverage_percent}%`}
          note={summary.coverage_percent == null ? "No coverage report in the source" : plural(summary.test_files ?? 0, "test file")}
        />
      </StatRow>
      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title="Findings by severity" aside={`${formatNumber(counts.new ?? 0)} new in this analysis`}>
          <SeverityBars counts={counts.severity ?? {}} href={(s) => `/findings?repo=${repository.id}&severity=${s}`} />
        </Panel>
        <Panel title="Health over time">
          <Trend name="Health score" max={100} points={trendPoints(history, (a) => a.score.value)} />
        </Panel>
      </div>
      {inventory && (
        <div className="grid gap-6 xl:grid-cols-2">
          <Panel title="Languages">
            <Bars unit="files" items={Object.entries(inventory.languages).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([key, value]) => ({ key, label: key, value }))} />
            {[...inventory.frameworks, ...inventory.build_tools].length > 0 && (
              <p className="mt-4 text-xs text-muted">
                Detected: {[...inventory.frameworks, ...inventory.build_tools].join(", ")}
              </p>
            )}
          </Panel>
          <Panel title="Security scanners" aside={`Sentinel engine ${analysis.engine_version}`} flush>
            <Table label="Security scanners">
              <thead>
                <tr>
                  <Th>Tool</Th>
                  <Th>Status</Th>
                  <Th right>Findings</Th>
                </tr>
              </thead>
              <tbody>
                {analysis.tools.map((tool) => (
                  <tr key={tool.tool}>
                    <Td>
                      {tool.tool} {tool.version}
                    </Td>
                    <Td>
                      {tool.status}
                      {tool.reason && `: ${tool.reason}`}
                    </Td>
                    <Td right>{tool.status === "completed" ? formatNumber(tool.findings) : "n/a"}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Panel>
        </div>
      )}
      <Panel title="Report">
        <p className="text-muted">Findings, metrics, method, versions and limitations of this analysis in one file.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {FORMATS.map(([format, text]) => (
            <Button key={format} asChild>
              <a href={`/api/v1/analyses/${analysis.id}/report?format=${format}`} download>
                {text}
              </a>
            </Button>
          ))}
        </div>
        {analysis.limitations.length > 0 && (
          <details className="mt-4 text-xs">
            <summary>Limitations of this analysis</summary>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
              {analysis.limitations.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </details>
        )}
      </Panel>
    </>
  );
}
