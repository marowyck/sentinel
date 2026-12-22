"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { formatDate, formatNumber } from "@/lib/utils";
import { Button } from "../ui/button";
import { SeverityCounts } from "../ui/marks";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { AddRepository } from "./add-repository";
import { useRepository } from "./repository";

export function RepositoriesPage() {
  const router = useRouter();
  const adding = useSearchParams().get("add") === "1";
  const { repositories, error, mutate } = useRepository();
  const setAdding = (open: boolean) => router.replace(open ? "/repositories?add=1" : "/repositories");

  return (
    <>
      <PageHeader title="Repositories">
        <Button variant="primary" onClick={() => setAdding(true)}>
          Add repository
        </Button>
      </PageHeader>
      {error ? (
        <Failure message={error.message} onRetry={() => mutate()} />
      ) : !repositories ? (
        <Loading />
      ) : (
        <Panel flush>
          {repositories.length === 0 ? (
            <Empty title="No repositories yet">
              <p>Add one by its GitHub address or as a ZIP file.</p>
            </Empty>
          ) : (
            <Table label="Repositories">
              <thead>
                <tr>
                  <Th>Name</Th>
                  <Th>Source</Th>
                  <Th right>Score</Th>
                  <Th>Findings</Th>
                  <Th right>Lines</Th>
                  <Th>Last analysis</Th>
                </tr>
              </thead>
              <tbody>
                {repositories.map((repository) => {
                  const latest = repository.latest_analysis;
                  return (
                    <tr key={repository.id} className="hover:bg-raised">
                      <Td>
                        <Link href={`/repositories/${repository.id}`} className="font-medium underline-offset-4 hover:underline">
                          {repository.name}
                        </Link>
                      </Td>
                      <Td>{repository.source === "github" ? (repository.private ? "GitHub, private" : "GitHub") : "Upload"}</Td>
                      <Td right>{latest?.score.value ?? "n/a"}</Td>
                      <Td>{latest ? <SeverityCounts counts={latest.counts.severity ?? {}} /> : "n/a"}</Td>
                      <Td right>{formatNumber(latest?.summary.loc)}</Td>
                      <Td>
                        {repository.active_analysis
                          ? `Running, ${repository.active_analysis.progress}%`
                          : latest
                            ? formatDate(latest.finished_at)
                            : "Never completed"}
                      </Td>
                    </tr>
                  );
                })}
              </tbody>
            </Table>
          )}
        </Panel>
      )}
      <AddRepository open={adding} onOpenChange={setAdding} />
    </>
  );
}
