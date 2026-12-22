"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi } from "@/lib/api";
import type { AiSettings, Analysis, FileMetrics, FindingDetail, Repository, Review, ReviewOutline, Suggestion } from "@/lib/types";
import { formatDate, formatNumber, label } from "@/lib/utils";
import { Dial } from "../micro/marks";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Field, FormError, Input } from "../ui/field";
import { OriginMark, SeverityMark } from "../ui/marks";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";
import { location } from "./findings-table";
import { WithAnalysis } from "./repository";

type Ask = { kind: "finding"; finding_id: string } | { kind: "file"; path: string } | { kind: "architecture" };

export function AiReviewPage() {
  return <WithAnalysis>{(repository, analysis) => <View key={repository.id} repository={repository} analysis={analysis} />}</WithAnalysis>;
}

function View({ repository, analysis }: { repository: Repository; analysis: Analysis }) {
  const router = useRouter();
  const findingId = useSearchParams().get("finding");
  const settings = useApi<AiSettings>("/ai/settings");
  const finding = useApi<FindingDetail>(findingId ? `/findings/${findingId}` : null);
  const path = `/repositories/${repository.id}/reviews`;
  const reviews = useApi<Review[]>(path, {
    refreshInterval: (data) => (data?.some((r) => r.status === "queued" || r.status === "running") ? 2000 : 0),
  });
  const [ask, setAsk] = useState<Ask | null>(null);
  const [outline, setOutline] = useState<ReviewOutline | null>(null);

  const prepare = useAction(async (next: Ask) => {
    setOutline(await api.post<ReviewOutline>(`${path}/preview`, next));
    setAsk(next);
  });
  const send = useAction(async () => {
    await api.post(path, ask);
    await reviews.mutate();
    setAsk(null);
    if (findingId) router.replace(`/ai-review?repo=${repository.id}`);
  });

  if (settings.error) return <Failure message={settings.error.message} onRetry={() => settings.mutate()} />;
  if (!settings.data) return <Loading />;
  const { provider, model, has_key: ready, providers } = settings.data;
  const providerName = providers.find((p) => p.id === provider)?.name ?? provider;

  return (
    <div className="space-y-6">
      <PageHeader title="AI review" description={repository.name} />
      {!ready ? (
        <Panel>
          <Empty title="No AI provider yet">
            <p>AI review is optional. Every other part of Sentinel works without it, and nothing is sent anywhere until you ask.</p>
            <Button asChild>
              <Link href="/settings#ai">Choose a provider</Link>
            </Button>
          </Empty>
        </Panel>
      ) : (
        <Panel title="Ask for a review" aside={`${providerName}, ${model}`}>
          <p className="max-w-prose text-muted">You see exactly what would be sent before it leaves this server. Suggestions are opinions from a model. They never change code or the health score.</p>
          <div className="mt-5">
            <FormError message={prepare.error} />
          </div>
          {finding.data ? (
            <div className="flex flex-wrap items-center justify-between gap-4 border p-4">
              <div className="min-w-0">
                <p>{finding.data.title}</p>
                <p className="narrow break-all text-xs text-muted">{location(finding.data)}</p>
              </div>
              <Button variant="primary" busy={prepare.busy} onClick={() => prepare.run({ kind: "finding", finding_id: finding.data!.id })}>
                Review this finding
              </Button>
            </div>
          ) : (
            <div className="grid gap-6 md:grid-cols-2">
              <FilePicker analysis={analysis} busy={prepare.busy} onPick={(file) => prepare.run({ kind: "file", path: file })} />
              <div className="space-y-1.5">
                <p className="text-xs">Architecture</p>
                <p className="text-xs text-muted">Sends folder names, metrics and imports between folders. No source code.</p>
                <Button busy={prepare.busy} onClick={() => prepare.run({ kind: "architecture" })}>
                  Review the architecture
                </Button>
              </div>
            </div>
          )}
        </Panel>
      )}
      {reviews.data?.map((review) => <ReviewCard key={review.id} review={review} repository={repository} />)}
      {ready && reviews.data?.length === 0 && <p className="text-muted">No reviews yet.</p>}
      <Dialog open={ask !== null} onOpenChange={(open) => !open && setAsk(null)} title="Send this to the provider?">
        <FormError message={send.error} />
        {outline && (
          <dl className="space-y-2 text-xs">
            <Line name="Provider" value={`${providerName}, ${model}`} />
            <Line name="File" value={outline.path ?? "None"} />
            <Line
              name="Source code"
              value={outline.includes_source ? `Lines ${outline.first_line} to ${outline.last_line}` : "Not included"}
            />
            {outline.omitted_lines > 0 && <Line name="Left out to fit" value={`${formatNumber(outline.omitted_lines)} lines`} />}
            <Line name="Size" value={`About ${formatNumber(outline.estimated_tokens)} tokens`} />
          </dl>
        )}
        <p className="mt-4 text-xs text-muted">Detected secrets are masked first. Your provider may charge for this request.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="quiet" onClick={() => setAsk(null)}>
            Cancel
          </Button>
          <Button variant="primary" busy={send.busy} onClick={() => send.run()}>
            Send
          </Button>
        </div>
      </Dialog>
    </div>
  );
}

function FilePicker({ analysis, busy, onPick }: { analysis: Analysis; busy: boolean; onPick: (path: string) => void }) {
  const files = useApi<FileMetrics[]>(`/analyses/${analysis.id}/files`).data ?? [];
  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        onPick(String(new FormData(event.currentTarget).get("path")));
      }}
    >
      <Field label="File">{(p) => <Input name="path" list="source-files" required placeholder="Type part of a path" {...p} />}</Field>
      <datalist id="source-files">
        {files.map((file) => (
          <option key={file.path} value={file.path} />
        ))}
      </datalist>
      <Button type="submit" busy={busy}>
        Review this file
      </Button>
    </form>
  );
}

function Line({ name, value }: { name: string; value: string }) {
  return (
    <div className="flex justify-between gap-6">
      <dt className="text-muted">{name}</dt>
      <dd className="break-all text-right">{value}</dd>
    </div>
  );
}

function ReviewCard({ review, repository }: { review: Review; repository: Repository }) {
  const waiting = review.status === "queued" || review.status === "running";
  const cost = review.cost_usd === null ? "" : `, about $${review.cost_usd.toFixed(4)}`;
  return (
    <Panel
      title={review.path ? review.path : label(review.kind)}
      aside={`${review.model}, ${formatDate(review.created_at)}`}
    >
      {waiting ? (
        <div role="status" className="flex items-center gap-4">
          <Dial progress={0} className="size-14" /> The model is reading
        </div>
      ) : review.status === "failed" ? (
        <p role="alert" className="border-l-2 border-high pl-3">
          {review.error}
        </p>
      ) : (
        <>
          <p className="max-w-prose whitespace-pre-line">{review.result.summary}</p>
          {review.result.suggestions?.length === 0 && <p className="mt-3 text-muted">The model had no suggestions it could tie to a line.</p>}
          <ul className="mt-5 space-y-5">
            {review.result.suggestions?.map((suggestion, index) => (
              <SuggestionItem key={index} suggestion={suggestion} index={index} review={review} repository={repository} />
            ))}
          </ul>
          <p className="narrow mt-5 text-xs text-muted">
            {formatNumber(review.input_tokens)} tokens in, {formatNumber(review.output_tokens)} out{cost}
            {review.result.dropped ? `. ${review.result.dropped} left out for pointing at code the model did not see` : ""}
          </p>
        </>
      )}
    </Panel>
  );
}

function SuggestionItem({ suggestion, index, review, repository }: { suggestion: Suggestion; index: number; review: Review; repository: Repository }) {
  const add = useAction(async () => {
    await api.post(`/reviews/${review.id}/suggestions/${index}/finding`);
    await refresh(`/repositories/${repository.id}/reviews`, "/findings");
    toast.success("Added to findings, marked as an AI suggestion");
  });
  return (
    <li className="border border-dotted border-muted p-4">
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <OriginMark origin="ai" />
        <SeverityMark severity={suggestion.severity} />
        <span className="text-muted">{label(suggestion.confidence)} confidence</span>
      </div>
      <p className="mt-3 font-medium">{suggestion.title}</p>
      {suggestion.path && <p className="narrow break-all text-xs text-muted">{location(suggestion)}</p>}
      <p className="mt-2 max-w-prose">{suggestion.explanation}</p>
      <p className="mt-2 max-w-prose whitespace-pre-line text-muted">{suggestion.suggestion}</p>
      <FormError message={add.error} />
      <div className="mt-4">
        {suggestion.finding_id ? (
          <Button size="sm" asChild>
            <Link href={`/findings/${suggestion.finding_id}`}>Open finding</Link>
          </Button>
        ) : (
          <Button size="sm" busy={add.busy} onClick={() => add.run()}>
            Add to findings
          </Button>
        )}
      </div>
    </li>
  );
}
