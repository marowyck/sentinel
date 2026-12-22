"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi } from "@/lib/api";
import type { Catalogue, DisabledRule, Repository } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Field, FormError, Input, Select, Textarea } from "../ui/field";
import { Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";

export function RepositorySettings({ repository, onChange }: { repository: Repository; onChange: (r: Repository) => void }) {
  const router = useRouter();
  const [deleting, setDeleting] = useState(false);
  const catalogue = useApi<Catalogue>("/rules").data;

  const save = useAction(async (form: FormData) => {
    const thresholds = Object.fromEntries(
      Object.keys(catalogue?.thresholds ?? {}).flatMap((name) => {
        const value = String(form.get(`threshold.${name}`) ?? "").trim();
        return value ? [[name, Number(value)]] : [];
      }),
    );
    const updated = await api.patch<Repository>(`/repositories/${repository.id}`, {
      name: form.get("name"),
      ...(repository.source === "github" && { branch: form.get("branch") || null }),
      exclude: String(form.get("exclude")).split("\n").map((l) => l.trim()).filter(Boolean),
      thresholds,
    });
    onChange(updated);
    await refresh("/repositories");
    toast.success("Saved. The next analysis uses these settings.");
  });

  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <Panel title="Analysis settings">
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void save.run(new FormData(event.currentTarget));
          }}
        >
          <FormError message={save.error} />
          <Field label="Name">{(p) => <Input name="name" defaultValue={repository.name} required maxLength={100} {...p} />}</Field>
          {repository.source === "github" && (
            <Field label="Branch" hint="Leave empty for the default branch">
              {(p) => <Input name="branch" defaultValue={repository.branch ?? ""} {...p} />}
            </Field>
          )}
          <Field label="Paths to leave out" hint="One pattern per line, such as legacy/**">
            {(p) => <Textarea name="exclude" defaultValue={repository.exclude.join("\n")} {...p} />}
          </Field>
          {catalogue && (
            <details>
              <summary className="text-xs">Limits used by the rules</summary>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {Object.entries(catalogue.thresholds).map(([name, value]) => (
                  <Field key={name} label={label(name)}>
                    {(p) => (
                      <Input
                        name={`threshold.${name}`}
                        type="number"
                        min={1}
                        max={100000}
                        placeholder={`Default ${value}`}
                        defaultValue={repository.thresholds[name] ?? ""}
                        {...p}
                      />
                    )}
                  </Field>
                ))}
              </div>
            </details>
          )}
          <Button type="submit" busy={save.busy}>
            Save settings
          </Button>
        </form>
      </Panel>
      <div className="space-y-6">
        <DisabledRules repository={repository} catalogue={catalogue} />
        <Panel title="Delete repository">
          <p className="text-muted">Removes its analyses, findings and history from Sentinel. The original repository is not touched.</p>
          <Button variant="danger" className="mt-4" onClick={() => setDeleting(true)}>
            Delete repository
          </Button>
        </Panel>
      </div>
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete ${repository.name}?`}
        description="Every analysis, finding and note about it is removed for good."
        action="Delete repository"
        onConfirm={async () => {
          await api.delete(`/repositories/${repository.id}`);
          router.replace("/repositories");
          await refresh("/repositories?", "/overview");
          await refresh("/repositories");
        }}
      />
    </div>
  );
}

function DisabledRules({ repository, catalogue }: { repository: Repository; catalogue?: Catalogue }) {
  const path = `/repositories/${repository.id}/disabled-rules`;
  const { data: disabled = [], mutate } = useApi<DisabledRule[]>(path);
  const [adding, setAdding] = useState(false);
  const names = Object.fromEntries((catalogue?.rules ?? []).map((r) => [r.id, r.name]));

  async function changed() {
    await mutate();
    await refresh("/findings", "/overview");
  }

  const disable = useAction(async (form: FormData) => {
    await api.put(`${path}/${form.get("rule")}`, { reason: form.get("reason") });
    await changed();
    setAdding(false);
  });
  const enable = useAction(async (rule: string) => {
    await api.delete(`${path}/${rule}`);
    await changed();
  });

  return (
    <Panel title="Disabled rules">
      <FormError message={enable.error} />
      {disabled.length === 0 ? (
        <p className="text-muted">Every rule is active for this repository.</p>
      ) : (
        <ul className="space-y-3">
          {disabled.map((rule) => (
            <li key={rule.rule_id} className="flex items-start justify-between gap-4 text-xs">
              <span className="min-w-0">
                {names[rule.rule_id] ?? rule.rule_id} <span className="text-muted">{rule.rule_id}</span>
                <span className="block text-muted">{rule.reason}</span>
              </span>
              <Button size="sm" disabled={enable.busy} onClick={() => enable.run(rule.rule_id)}>
                Enable
              </Button>
            </li>
          ))}
        </ul>
      )}
      <Button className="mt-4" disabled={!catalogue} onClick={() => setAdding(true)}>
        Disable a rule
      </Button>
      <Dialog
        open={adding}
        onOpenChange={setAdding}
        title="Disable a rule"
        description="Its open findings are marked as ignored with your reason, and it stops counting."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void disable.run(new FormData(event.currentTarget));
          }}
        >
          <FormError message={disable.error} />
          <Field label="Rule">
            {(p) => (
              <Select name="rule" {...p}>
                {catalogue?.rules
                  .filter((r) => !disabled.some((d) => d.rule_id === r.id))
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.id} {r.name}
                    </option>
                  ))}
              </Select>
            )}
          </Field>
          <Field label="Reason">{(p) => <Textarea name="reason" required minLength={3} maxLength={500} {...p} />}</Field>
          <Button type="submit" variant="primary" className="w-full" busy={disable.busy}>
            Disable rule
          </Button>
        </form>
      </Dialog>
    </Panel>
  );
}
