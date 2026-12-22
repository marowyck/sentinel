"use client";

import Link from "next/link";
import { useApi } from "@/lib/api";
import type { Analysis, Repository, Severity } from "@/lib/types";
import { SEVERITIES } from "@/lib/types";
import { formatDate, formatNumber, label, plural } from "@/lib/utils";
import { SeverityBars } from "../charts/bars";
import { ScoreDial } from "../charts/score";
import { Button } from "../ui/button";
import { SeverityCounts } from "../ui/marks";
import { Empty, Failure, Loading, PageHeader, Panel, Stat, StatRow } from "../ui/panel";

interface Overview {
  repositories: Repository[];
  recent: Analysis[];
}

const running = (data?: Overview) => data?.recent.some((a) => a.status === "running" || a.status === "queued");

export function OverviewPage() {
  const { data, error, mutate } = useApi<Overview>("/overview", { refreshInterval: (d) => (running(d) ? 2000 : 0) });
  if (error) return <Failure message={error.message} onRetry={() => mutate()} />;
  if (!data) return <Loading />;
  if (data.repositories.length === 0) {
    return (
      <>
        <PageHeader title="Overview" />
        <Panel>
          <Empty title="Nothing analysed yet">
            <p>Add a public GitHub repository or upload a ZIP. The first results usually take under a minute.</p>
            <Button asChild variant="primary">
              <Link href="/repositories?add=1">Add repository</Link>
            </Button>
          </Empty>
        </Panel>
      </>
    );
  }

  const analysed = data.repositories.filter((r) => r.latest_analysis);
  const latest = analysed.map((r) => r.latest_analysis as Analysis);
  const totals = Object.fromEntries(
    SEVERITIES.map((s) => [s, latest.reduce((sum, a) => sum + (a.counts.severity?.[s] ?? 0), 0)]),
  ) as Record<Severity, number>;
  const sum = (key: "loc" | "source_files") => latest.reduce((total, a) => total + (a.summary[key] ?? 0), 0);
  const worst = [...analysed].sort((a, b) => score(a) - score(b));

  return (
    <div className="space-y-6">
      <PageHeader title="Overview" description={`${plural(data.repositories.length, "repository", "repositories")}, latest results of each`}>
        <Button asChild variant="primary">
          <Link href="/repositories?add=1">Add repository</Link>
        </Button>
      </PageHeader>
      <StatRow className="grid-cols-2 lg:grid-cols-4">
        <Stat label="Findings" value={formatNumber(Object.values(totals).reduce((a, b) => a + b, 0))} />
        <Stat label="Critical and high" value={formatNumber(totals.critical + totals.high)} />
        <Stat label="Source files" value={formatNumber(sum("source_files"))} />
        <Stat label="Lines of code" value={formatNumber(sum("loc"))} />
      </StatRow>
      <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
        <Panel title="Health by repository" aside="Lowest first">
          {worst.length === 0 ? (
            <p className="text-muted">No completed analysis yet.</p>
          ) : (
            <ul className="grid gap-x-6 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
              {worst.map((repository) => (
                <li key={repository.id}>
                  <Link href={`/repositories/${repository.id}`} className="block p-2 hover:bg-raised">
                    <ScoreDial score={repository.latest_analysis?.score ?? {}} className="mx-auto max-w-44" />
                    <span className="mt-2 block truncate text-center">{repository.name}</span>
                    <span className="mt-1 flex justify-center text-xs">
                      <SeverityCounts counts={repository.latest_analysis?.counts.severity ?? {}} />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <div className="space-y-6">
          <Panel title="Findings by severity">
            <SeverityBars counts={totals} />
          </Panel>
          <Panel title="Recent analyses" flush>
            <ul className="divide-y">
              {data.recent.slice(0, 7).map((analysis) => (
                <li key={analysis.id}>
                  <Link href={`/repositories/${analysis.repository_id}`} className="flex justify-between gap-3 px-4 py-2.5 text-xs hover:bg-raised">
                    <span className="min-w-0">
                      <span className="block truncate">{analysis.repository_name}</span>
                      <span className="text-muted">{formatDate(analysis.created_at)}</span>
                    </span>
                    <span className="shrink-0 text-right">
                      {analysis.status === "completed" ? `Score ${analysis.score.value ?? "n/a"}` : label(analysis.status)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function score(repository: Repository): number {
  return repository.latest_analysis?.score.value ?? 101;
}
