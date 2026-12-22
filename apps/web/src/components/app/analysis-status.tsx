"use client";

import { toast } from "sonner";
import { api, refresh } from "@/lib/api";
import type { Analysis } from "@/lib/types";
import { label } from "@/lib/utils";
import { Dial } from "../micro/marks";
import { Button } from "../ui/button";

const STAGES: Record<string, string> = {
  queued: "Waiting for a worker",
  source: "Reading the source",
  inventory: "Listing files",
  parsing: "Parsing and measuring",
  dependencies: "Building the dependency graph",
  duplication: "Looking for duplicated code",
  rules: "Applying rules",
  security: "Running security scanners",
  scoring: "Computing the score",
};

async function act(analysis: Analysis, action: "cancel" | "retry") {
  try {
    await api.post(`/analyses/${analysis.id}/${action}`);
  } catch (error) {
    toast.error((error as Error).message);
  }
  await refresh("/repositories", "/overview");
}

export function RunningAnalysis({ analysis }: { analysis: Analysis }) {
  return (
    <section aria-live="polite" className="flex flex-wrap items-center gap-5 border border-edge bg-panel p-4">
      <Dial progress={analysis.progress} className="size-20 shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="font-medium">{analysis.cancel_requested ? "Stopping" : (STAGES[analysis.stage] ?? label(analysis.stage))}</p>
        <p className="figures mt-1 text-muted">{analysis.progress}% done</p>
      </div>
      <Button size="sm" disabled={analysis.cancel_requested} onClick={() => act(analysis, "cancel")}>
        Cancel analysis
      </Button>
    </section>
  );
}

export function StoppedAnalysis({ analysis }: { analysis: Analysis }) {
  return (
    <section role="alert" className="flex flex-wrap items-center justify-between gap-4 border border-high/60 bg-panel p-4">
      <div className="min-w-0">
        <p className="font-medium">{analysis.status === "cancelled" ? "The last analysis was cancelled" : "The last analysis failed"}</p>
        {analysis.error && <p className="mt-1 text-muted">{analysis.error}</p>}
      </div>
      <Button size="sm" onClick={() => act(analysis, "retry")}>
        Run it again
      </Button>
    </section>
  );
}

/** Results may be incomplete, and the reader has to know before trusting a zero. */
export function PartialNotice({ analysis }: { analysis: Analysis }) {
  if (!analysis.partial) return null;
  const broken = analysis.tools.filter((t) => t.status === "failed" || t.status === "unavailable");
  return (
    <section className="border border-high/60 bg-panel p-4">
      <p className="font-medium">This analysis is partial</p>
      <ul className="mt-1 text-muted">
        {broken.map((tool) => (
          <li key={tool.tool}>
            {tool.tool} did not run: {tool.reason || tool.status}
          </li>
        ))}
        {broken.length === 0 && analysis.limitations.map((text) => <li key={text}>{text}</li>)}
      </ul>
    </section>
  );
}
