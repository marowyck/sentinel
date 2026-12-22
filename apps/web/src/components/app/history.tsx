"use client";

import Link from "next/link";
import { useApi } from "@/lib/api";
import type { Analysis } from "@/lib/types";
import { duration, formatDate, formatNumber, label, shortCommit } from "@/lib/utils";
import { Trend, type TrendPoint } from "../charts/trend";
import { Button } from "../ui/button";
import { SeverityCounts } from "../ui/marks";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { useRepository } from "./repository";

export function trendPoints(analyses: Analysis[], measure: (a: Analysis) => number | null | undefined): TrendPoint[] {
  return analyses
    .filter((a) => a.status === "completed")
    .reverse()
    .flatMap((a) => {
      const value = measure(a);
      return value === null || value === undefined
        ? []
        : [{ id: a.id, date: a.finished_at ?? a.created_at, value, note: shortCommit(a.commit_sha) }];
    });
}

export function HistoryPage() {
  const { repository, isLoading, error } = useRepository();
  const history = useApi<Analysis[]>(repository ? `/repositories/${repository.id}/analyses` : null, {
    refreshInterval: (data) => (data?.some((a) => a.status === "running" || a.status === "queued") ? 2000 : 0),
  });
  const problem = error ?? history.error;
  if (problem) return <Failure message={problem.message} onRetry={() => history.mutate()} />;
  if (isLoading || history.isLoading) return <Loading />;
  if (!repository || !history.data) {
    return (
      <Empty title="No repositories yet">
        <Button asChild variant="primary">
          <Link href="/repositories?add=1">Add repository</Link>
        </Button>
      </Empty>
    );
  }
  const analyses = history.data;
  return (
    <div className="space-y-6">
      <PageHeader title="Analysis history" description={repository.name} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title="Health score">
          <Trend name="Health score" max={100} points={trendPoints(analyses, (a) => a.score.value)} />
        </Panel>
        <Panel title="Findings">
          <Trend name="Findings" points={trendPoints(analyses, (a) => a.counts.total)} />
        </Panel>
      </div>
      <Panel title="All analyses" flush>
        <Table label="Analyses">
          <thead>
            <tr>
              <Th>Started</Th>
              <Th>Status</Th>
              <Th>Commit</Th>
              <Th right>Score</Th>
              <Th>Findings</Th>
              <Th right>New</Th>
              <Th right>Lines</Th>
              <Th right>Time</Th>
              <Th>Engine</Th>
            </tr>
          </thead>
          <tbody>
            {analyses.map((analysis) => (
              <tr key={analysis.id}>
                <Td className="whitespace-nowrap">{formatDate(analysis.created_at)}</Td>
                <Td>
                  {label(analysis.status)}
                  {analysis.partial && ", partial"}
                  {analysis.error && <p className="max-w-xs text-muted">{analysis.error}</p>}
                </Td>
                <Td>{shortCommit(analysis.commit_sha)}</Td>
                <Td right>{analysis.score.value ?? "n/a"}</Td>
                <Td>{analysis.status === "completed" ? <SeverityCounts counts={analysis.counts.severity ?? {}} /> : "n/a"}</Td>
                <Td right>{formatNumber(analysis.counts.new)}</Td>
                <Td right>{formatNumber(analysis.summary.loc)}</Td>
                <Td right>{duration(analysis.started_at, analysis.finished_at)}</Td>
                <Td>{analysis.engine_version ?? "n/a"}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}
