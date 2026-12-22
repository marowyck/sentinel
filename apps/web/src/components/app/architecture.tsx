"use client";

import { useState } from "react";
import { toast } from "sonner";
import { api, useApi } from "@/lib/api";
import { type Analysis, type Architecture, type ArchitectureRule, type Repository, SEVERITIES } from "@/lib/types";
import { formatNumber, label } from "@/lib/utils";
import { Bars } from "../charts/bars";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Check, Field, FormError, Input, Select, Textarea } from "../ui/field";
import { SeverityMark } from "../ui/marks";
import { Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { useAction } from "../ui/use-action";
import { AnalysisLine, WithAnalysis } from "./repository";

const CONDITIONS = { must_not_import: "must not import", may_only_import: "may only import" };
const RESULTS = { passed: "Passed", failed: "Failed", not_applicable: "No matching files" };

export function ArchitecturePage() {
  return <WithAnalysis>{(repository, analysis) => <View key={analysis.id} repository={repository} analysis={analysis} />}</WithAnalysis>;
}

function View({ repository, analysis }: { repository: Repository; analysis: Analysis }) {
  const { data, error, mutate } = useApi<Architecture>(`/analyses/${analysis.id}/architecture`);
  if (error) return <Failure message={error.message} onRetry={() => mutate()} />;
  if (!data) return <Loading />;
  const layers = Object.entries(data.layout.layers);
  return (
    <div className="space-y-6">
      <PageHeader title="Architecture" description={<AnalysisLine repository={repository} analysis={analysis} />} />
      <Panel title="Rule results" flush>
        {data.rules.length === 0 ? (
          <p className="p-4 text-muted">No architecture rules were set when this analysis ran. Add one below, then analyse again.</p>
        ) : (
          <Table label="Architecture rule results">
            <thead>
              <tr>
                <Th>Result</Th>
                <Th>Rule</Th>
                <Th>Condition</Th>
                <Th>Severity</Th>
                <Th right>Files checked</Th>
                <Th right>Violations</Th>
              </tr>
            </thead>
            <tbody>
              {data.rules.map((rule) => (
                <tr key={rule.id}>
                  <Td className={rule.status === "failed" ? "text-high" : undefined}>{RESULTS[rule.status]}</Td>
                  <Td>
                    {rule.name}
                    <p className="text-muted">{rule.description}</p>
                  </Td>
                  <Td>
                    <Condition rule={rule} />
                  </Td>
                  <Td>
                    <SeverityMark severity={rule.severity} />
                  </Td>
                  <Td right>{formatNumber(rule.files_checked)}</Td>
                  <Td right>{formatNumber(rule.violations)}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Panel>
      <CustomRules repository={repository} />
      <Panel title="Detected layout" aside="Inferred from folder names">
        {layers.length === 0 ? (
          <p className="text-muted">No common layer names were found in the folder structure.</p>
        ) : (
          <Bars unit="files" items={layers.sort((a, b) => b[1] - a[1]).map(([key, value]) => ({ key, label: label(key), value }))} />
        )}
        {data.layout.features.length > 0 && <p className="mt-4 text-xs text-muted">Feature folders: {data.layout.features.join(", ")}</p>}
      </Panel>
    </div>
  );
}

function Condition({ rule }: { rule: Pick<ArchitectureRule, "source" | "condition" | "target"> }) {
  return (
    <>
      <code>{rule.source}</code> <span className="text-muted">{CONDITIONS[rule.condition]}</span> <code>{rule.target}</code>
    </>
  );
}

function CustomRules({ repository }: { repository: Repository }) {
  const path = `/repositories/${repository.id}/architecture-rules`;
  const { data: rules, error, mutate } = useApi<ArchitectureRule[]>(path);
  const [editing, setEditing] = useState<ArchitectureRule | "new" | null>(null);
  const [deleting, setDeleting] = useState<ArchitectureRule | null>(null);

  const save = useAction(async (form: FormData) => {
    const body = { ...Object.fromEntries(form), enabled: form.get("enabled") === "on" };
    if (editing === "new") await api.post(path, body);
    else await api.put(`${path}/${(editing as ArchitectureRule).id}`, body);
    await mutate();
    setEditing(null);
    toast.success("Rule saved. It applies from the next analysis.");
  });
  const current = editing === "new" ? null : editing;

  return (
    <Panel
      title="Your rules"
      aside={
        <Button size="sm" onClick={() => setEditing("new")}>
          Add rule
        </Button>
      }
      flush
    >
      {error ? (
        <Failure message={error.message} />
      ) : !rules ? (
        <Loading rows={3} />
      ) : rules.length === 0 ? (
        <p className="p-4 text-muted">
          Say which folders may depend on which. For example, <code>src/components/**</code> must not import <code>src/db/**</code>. Rules in a <code>.sentinel.yml</code> file inside the repository also count.
        </p>
      ) : (
        <ul className="divide-y">
          {rules.map((rule) => (
            <li key={rule.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs">
              <div className="min-w-0">
                <p>
                  {rule.name} {!rule.enabled && <span className="text-muted">(off)</span>}
                </p>
                <p className="narrow mt-1 break-all">
                  <Condition rule={rule} />
                </p>
              </div>
              <div className="flex gap-1">
                <Button size="sm" onClick={() => setEditing(rule)} aria-label={`Edit ${rule.name}`}>
                  Edit
                </Button>
                <Button size="sm" variant="quiet" onClick={() => setDeleting(rule)} aria-label={`Delete ${rule.name}`}>
                  Delete
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)} title={current ? "Edit rule" : "Add rule"} wide>
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault();
            void save.run(new FormData(event.currentTarget));
          }}
        >
          <div className="sm:col-span-2">
            <FormError message={save.error} />
          </div>
          <Field label="Identifier" hint="Letters, numbers, dash and underscore">
            {(p) => <Input name="key" required pattern="[A-Za-z0-9][A-Za-z0-9_\-]*" maxLength={40} defaultValue={current?.key} placeholder="ui-no-db" {...p} />}
          </Field>
          <Field label="Name">{(p) => <Input name="name" required maxLength={100} defaultValue={current?.name} {...p} />}</Field>
          <Field label="Files in">{(p) => <Input name="source" required maxLength={300} defaultValue={current?.source} placeholder="src/components/**" {...p} />}</Field>
          <Field label="Condition">
            {(p) => (
              <Select name="condition" defaultValue={current?.condition} {...p}>
                {Object.entries(CONDITIONS).map(([value, text]) => (
                  <option key={value} value={value}>
                    {text}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="Files in the target">{(p) => <Input name="target" required maxLength={300} defaultValue={current?.target} placeholder="src/db/**" {...p} />}</Field>
          <Field label="Severity">
            {(p) => (
              <Select name="severity" defaultValue={current?.severity ?? "medium"} {...p}>
                {SEVERITIES.map((s) => (
                  <option key={s} value={s}>
                    {label(s)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <div className="sm:col-span-2">
            <Field label="Why it matters (optional)">{(p) => <Textarea name="description" maxLength={500} defaultValue={current?.description} {...p} />}</Field>
          </div>
          <Check name="enabled" label="Active" defaultChecked={current?.enabled ?? true} />
          <Button type="submit" variant="primary" busy={save.busy}>
            Save rule
          </Button>
        </form>
      </Dialog>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete ${deleting?.name ?? "rule"}?`}
        description="Findings it created are resolved in the next analysis."
        action="Delete rule"
        onConfirm={async () => {
          await api.delete(`${path}/${deleting?.id}`);
          await mutate();
        }}
      />
    </Panel>
  );
}
