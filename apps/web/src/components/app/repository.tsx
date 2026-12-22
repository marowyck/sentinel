"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect } from "react";
import { useApi } from "@/lib/api";
import type { Analysis, Repository } from "@/lib/types";
import { formatDate, shortCommit } from "@/lib/utils";
import { Button } from "../ui/button";
import { Empty, Failure, Loading } from "../ui/panel";

const STORAGE = "sentinel.repository";
const POLL_MS = 1500;

/** The repository in the address, or else the one used last, or else the first. */
export function useRepository() {
  const requested = useSearchParams().get("repo");
  const list = useApi<Repository[]>("/repositories", {
    refreshInterval: (data) => (data?.some((r) => r.active_analysis) ? POLL_MS : 0),
  });
  const remembered = typeof window === "undefined" ? null : window.localStorage.getItem(STORAGE);
  const find = (id: string | null) => list.data?.find((r) => r.id === id);
  const repository = find(requested) ?? find(remembered) ?? list.data?.[0] ?? null;
  const id = repository?.id;

  useEffect(() => {
    if (id) window.localStorage.setItem(STORAGE, id);
  }, [id]);

  return { ...list, repositories: list.data, repository };
}

/** Shared states of every page that shows results of one repository. */
export function WithAnalysis({
  children,
}: {
  children: (repository: Repository, analysis: Analysis) => React.ReactNode;
}) {
  const { repository, error, isLoading, mutate } = useRepository();
  if (error) return <Failure message={error.message} onRetry={() => mutate()} />;
  if (isLoading) return <Loading />;
  if (!repository) {
    return (
      <Empty title="No repositories yet">
        <p>Add a repository to see its results here.</p>
        <Button asChild variant="primary">
          <Link href="/repositories?add=1">Add repository</Link>
        </Button>
      </Empty>
    );
  }
  if (!repository.latest_analysis) {
    const running = repository.active_analysis;
    return (
      <Empty title={running ? "The first analysis is running" : "No completed analysis"}>
        <p>{running ? "Results appear here as soon as it finishes." : "Open the repository to see what happened and run it again."}</p>
        <Button asChild>
          <Link href={`/repositories/${repository.id}`}>Open {repository.name}</Link>
        </Button>
      </Empty>
    );
  }
  return <>{children(repository, repository.latest_analysis)}</>;
}

export function AnalysisLine({ repository, analysis }: { repository: Repository; analysis: Analysis }) {
  return (
    <>
      {repository.name}, {shortCommit(analysis.commit_sha)}, {formatDate(analysis.finished_at)}
    </>
  );
}
