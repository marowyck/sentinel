"use client";

import Link from "next/link";
import { query, useApi } from "@/lib/api";
import type { Analysis, FindingPage, Repository, ToolRun } from "@/lib/types";
import { formatNumber } from "@/lib/utils";
import { SeverityBars } from "../charts/bars";
import { Button } from "../ui/button";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { PartialNotice } from "./analysis-status";
import { FindingsTable } from "./findings-table";
import { AnalysisLine, WithAnalysis } from "./repository";

const COVERS: Record<string, string> = {
  gitleaks: "Passwords, keys and tokens in the source",
  "osv-scanner": "Known vulnerabilities in declared dependencies",
  semgrep: "Dangerous code patterns, such as injection",
};
const SHOWN = 50;

export function SecurityPage() {
  return <WithAnalysis>{(repository, analysis) => <View repository={repository} analysis={analysis} />}</WithAnalysis>;
}

function View({ repository, analysis }: { repository: Repository; analysis: Analysis }) {
  const { data, error, mutate } = useApi<FindingPage>(
    `/findings${query({ repository_id: repository.id, category: "security", status: ["open", "in_progress"], size: SHOWN })}`,
  );
  const complete = analysis.tools.length > 0 && analysis.tools.every((t) => t.status === "completed");
  return (
    <div className="space-y-6">
      <PageHeader title="Security" description={<AnalysisLine repository={repository} analysis={analysis} />} />
      <PartialNotice analysis={analysis} />
      <div className="grid gap-px border bg-line md:grid-cols-3">
        {analysis.tools.map((tool) => (
          <Scanner key={tool.tool} tool={tool} />
        ))}
      </div>
      {error ? (
        <Failure message={error.message} onRetry={() => mutate()} />
      ) : !data ? (
        <Loading />
      ) : data.total === 0 ? (
        <Panel>
          <Empty title={complete ? "No open security findings" : "No open findings from the scanners that ran"}>
            <p>
              {complete
                ? "The three scanners finished and matched nothing. That lowers the risk, but it does not prove the code is safe."
                : "Some scanners did not run, so this is not a complete answer."}
            </p>
          </Empty>
        </Panel>
      ) : (
        <>
          <Panel title="Open findings by severity" className="max-w-2xl">
            <SeverityBars counts={data.severity} href={(s) => `/findings?repo=${repository.id}&category=security&severity=${s}`} />
          </Panel>
          <Panel title="Open security findings" aside={`${formatNumber(data.items.length)} of ${formatNumber(data.total)}`} flush>
            <FindingsTable findings={data.items} />
            {data.total > SHOWN && (
              <div className="border-t p-3">
                <Button size="sm" asChild>
                  <Link href={`/findings?repo=${repository.id}&category=security`}>See all</Link>
                </Button>
              </div>
            )}
          </Panel>
        </>
      )}
    </div>
  );
}

function Scanner({ tool }: { tool: ToolRun }) {
  const ran = tool.status === "completed";
  return (
    <div className="flex flex-col bg-panel p-4">
      <p className="flex justify-between gap-3">
        <span className="font-medium">{tool.tool}</span>
        <span className="narrow text-xs text-muted">{tool.version}</span>
      </p>
      <p className="mt-1 text-xs text-muted">{COVERS[tool.tool]}</p>
      <p className="dot mt-auto pt-3 text-3xl leading-none">{ran ? tool.findings : "--"}</p>
      <p className="mt-2 text-xs">{ran ? "matches" : `Did not run: ${tool.reason || tool.status}`}</p>
    </div>
  );
}
