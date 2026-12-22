"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api, refresh, useApi } from "@/lib/api";
import type { FindingDetail, FindingEvent } from "@/lib/types";
import { formatDate, label } from "@/lib/utils";
import { Button } from "../ui/button";
import { OriginMark, SeverityMark, StatusText } from "../ui/marks";
import { Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { Code } from "./code";
import { location } from "./findings-table";
import { StatusDialog } from "./status-dialog";

export function FindingPage({ id }: { id: string }) {
  const { data: finding, error, mutate } = useApi<FindingDetail>(`/findings/${id}`);
  const [editing, setEditing] = useState(false);
  if (error) return <Failure message={error.message} onRetry={() => mutate()} />;
  if (!finding) return <Loading />;

  const details: [string, React.ReactNode][] = [
    ["Severity", <SeverityMark key="s" severity={finding.severity} />],
    ["Status", <StatusText key="t" status={finding.status} />],
    ["Origin", <OriginMark key="o" origin={finding.origin} confidence={finding.confidence} />],
    ["Category", label(finding.category)],
    ["Rule", finding.rule_id],
    ["Detected by", finding.source],
    ["First seen", formatDate(finding.created_at)],
    ["Last seen", formatDate(finding.last_seen_at)],
  ];

  return (
    <div>
      <Link
        href={`/findings?repo=${finding.repository_id}`}
        className="mb-4 inline-flex items-center gap-2 text-xs text-muted hover:text-ink"
      >
        <ArrowLeft className="size-3.5" aria-hidden /> Findings in {finding.repository_name}
      </Link>
      <PageHeader title={finding.title} description={<span className="break-all">{location(finding)}</span>}>
        {finding.origin !== "ai" && finding.path && (
          <Button asChild>
            <Link href={`/ai-review?repo=${finding.repository_id}&finding=${finding.id}`}>Ask AI about it</Link>
          </Button>
        )}
        <Button variant="primary" onClick={() => setEditing(true)}>
          Change status
        </Button>
      </PageHeader>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-6">
          <Panel title="What was found">
            <p>{finding.message}</p>
            {finding.origin === "heuristic" && (
              <p className="mt-3 text-muted">This is inferred from the shape of the code. Check it before acting on it.</p>
            )}
            {finding.origin === "ai" && (
              <p className="mt-3 text-muted">A language model wrote this and someone added it as a finding. It has not been proven and never counts in the health score.</p>
            )}
            {finding.evidence && (
              <pre className="narrow mt-4 overflow-x-auto border bg-ground p-3 text-xs" tabIndex={0} aria-label="Evidence">
                {finding.evidence}
              </pre>
            )}
          </Panel>
          {finding.source_code && (
            <Panel title="Source" aside={finding.source_code.truncated ? "Shortened" : undefined} flush>
              <Code
                start={finding.source_code.start}
                lines={finding.source_code.lines}
                from={finding.start_line}
                to={finding.end_line}
                label={`Source of ${finding.path}`}
              />
            </Panel>
          )}
          <Panel title="Recommendation">
            <p>{finding.recommendation}</p>
            {finding.references.length > 0 && (
              <ul className="mt-3 space-y-1">
                {finding.references.map((reference) => (
                  <li key={reference} className="break-all">
                    {reference.startsWith("https://") ? (
                      <a href={reference} target="_blank" rel="noreferrer noopener" className="underline underline-offset-4">
                        {reference}
                      </a>
                    ) : (
                      reference
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
        <div className="space-y-6">
          <Panel title="Details">
            <dl className="narrow space-y-2.5 text-xs">
              {details.map(([name, value]) => (
                <div key={name} className="flex justify-between gap-4">
                  <dt className="text-muted">{name}</dt>
                  <dd className="text-right">{value}</dd>
                </div>
              ))}
            </dl>
          </Panel>
          <Panel title="History">
            <ol className="space-y-4 text-xs">
              {finding.events.map((event) => (
                <li key={event.id} className="border-l border-edge pl-3">
                  <p>{describe(event)}</p>
                  {event.note && <p className="mt-0.5 text-muted">{event.note}</p>}
                  <p className="narrow mt-0.5 text-muted">
                    {event.actor ?? "Sentinel"}, {formatDate(event.created_at)}
                  </p>
                </li>
              ))}
            </ol>
          </Panel>
        </div>
      </div>
      {editing && (
        <StatusDialog
          open
          onOpenChange={setEditing}
          current={finding.status}
          title="Change status"
          onSubmit={async (status, note) => {
            await mutate(await api.patch<FindingDetail>(`/findings/${id}`, { status, note }), { revalidate: false });
            await refresh("/findings?", "/repositories", "/overview");
          }}
        />
      )}
    </div>
  );
}

function describe(event: FindingEvent): string {
  if (event.from && event.to) return `${label(event.from)} to ${label(event.to).toLowerCase()}`;
  return label(event.kind);
}
