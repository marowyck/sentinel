"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, forgetEverything, useApi, useUser } from "@/lib/api";
import type { AiSettings, ApiToken, User } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Field, FormError, Input, Select } from "../ui/field";
import { Loading, PageHeader, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";

function submitWith(run: (form: FormData) => Promise<boolean>, reset = false) {
  return async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    if ((await run(new FormData(form))) && reset) form.reset();
  };
}

export function SettingsPage() {
  const { data: user, mutate } = useUser();
  if (!user) return <Loading />;
  return (
    <>
      <PageHeader title="Settings" />
      <div className="gap-6 xl:columns-2 [&>*]:mb-6 [&>*]:break-inside-avoid">
        <Profile user={user} onChange={mutate} />
        {user.has_password && <Password />}
        <GitHub user={user} onChange={mutate} />
        <Ai />
        <Tokens />
        <DeleteAccount user={user} />
      </div>
    </>
  );
}

function Profile({ user, onChange }: { user: User; onChange: () => void }) {
  const save = useAction(async (form: FormData) => {
    await api.patch("/auth/me", { name: form.get("name") });
    onChange();
    toast.success("Name saved");
  });
  return (
    <Panel title="Profile">
      <form className="space-y-4" onSubmit={submitWith(save.run)}>
        <FormError message={save.error} />
        <Field label="Name">{(p) => <Input name="name" required maxLength={100} defaultValue={user.name} autoComplete="name" {...p} />}</Field>
        <Field label="Email">{(p) => <Input value={user.email} readOnly {...p} />}</Field>
        <Button type="submit" busy={save.busy}>
          Save name
        </Button>
      </form>
    </Panel>
  );
}

function Password() {
  const save = useAction(async (form: FormData) => {
    await api.post("/auth/password", { current: form.get("current"), new: form.get("new") });
    toast.success("Password changed. Other devices were signed out.");
  });
  return (
    <Panel title="Password">
      <form className="space-y-4" onSubmit={submitWith(save.run, true)}>
        <FormError message={save.error} />
        <Field label="Current password">{(p) => <Input name="current" type="password" required autoComplete="current-password" {...p} />}</Field>
        <Field label="New password" hint="At least 10 characters">
          {(p) => <Input name="new" type="password" required minLength={10} autoComplete="new-password" {...p} />}
        </Field>
        <Button type="submit" busy={save.busy}>
          Change password
        </Button>
      </form>
    </Panel>
  );
}

function GitHub({ user, onChange }: { user: User; onChange: () => void }) {
  const config = useApi<{ github: boolean }>("/auth/config").data;
  const failed = useSearchParams().get("error") === "github_taken";
  const [leaving, setLeaving] = useState(false);
  return (
    <Panel title="GitHub">
      <div id="github" className="scroll-mt-20 space-y-4">
        <FormError message={failed ? "That GitHub account belongs to another Sentinel user." : undefined} />
        {!config?.github ? (
          <p className="text-muted">GitHub sign-in is not set up on this server. Public repositories work without it.</p>
        ) : (
          <>
            <p className="text-muted">
              {user.github_login ? `Connected as ${user.github_login}.` : "Not connected."}{" "}
              {user.github_private ? "Private repositories can be analysed." : "Private repositories need a separate permission."}
            </p>
            <div className="flex flex-wrap gap-2">
              {!user.github_private && (
                <Button asChild>
                  <a href="/api/v1/auth/github/start?purpose=private">Allow private repositories</a>
                </Button>
              )}
              {user.github_login && (
                <Button variant="quiet" onClick={() => setLeaving(true)}>
                  Disconnect
                </Button>
              )}
            </div>
          </>
        )}
      </div>
      <ConfirmDialog
        open={leaving}
        onOpenChange={setLeaving}
        title="Disconnect GitHub?"
        description="Sentinel forgets its access to your private repositories. Existing results stay."
        action="Disconnect"
        onConfirm={async () => {
          await api.delete("/auth/github");
          onChange();
        }}
      />
    </Panel>
  );
}

function Ai() {
  const { data: settings, mutate } = useApi<AiSettings>("/ai/settings");
  if (!settings) return <Loading rows={3} />;
  return <AiForm key={`${settings.provider}${settings.model}`} settings={settings} onChange={mutate} />;
}

function AiForm({ settings, onChange }: { settings: AiSettings; onChange: () => void }) {
  const [provider, setProvider] = useState(settings.provider ?? settings.providers[0]?.id ?? "");
  const [removing, setRemoving] = useState(false);
  const save = useAction(async (form: FormData) => {
    await api.put("/ai/settings", { provider, model: form.get("model"), key: form.get("key") || null });
    onChange();
    toast.success("AI provider saved");
  });
  const saved = settings.has_key && settings.provider === provider;
  return (
    <Panel title="AI provider" aside="Optional">
      <form id="ai" className="scroll-mt-20 space-y-4" onSubmit={submitWith(save.run)}>
        <FormError message={save.error} />
        <Field label="Provider">
          {(p) => (
            <Select value={provider} onChange={(e) => setProvider(e.target.value)} {...p}>
              {settings.providers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Model">
          {(p) => (
            <Input
              key={provider}
              name="model"
              required
              defaultValue={saved ? (settings.model ?? "") : settings.providers.find((i) => i.id === provider)?.default_model}
              {...p}
            />
          )}
        </Field>
        <Field label="API key" hint={saved ? "A key is saved. Leave empty to keep it." : "Stored encrypted and never shown again"}>
          {(p) => <Input name="key" type="password" autoComplete="off" required={!saved} {...p} />}
        </Field>
        <div className="flex gap-2">
          <Button type="submit" busy={save.busy}>
            Save provider
          </Button>
          {settings.has_key && (
            <Button variant="quiet" onClick={() => setRemoving(true)}>
              Remove key
            </Button>
          )}
        </div>
      </form>
      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title="Remove the AI key?"
        description="AI review stops working until you add another key. Past reviews stay."
        action="Remove key"
        onConfirm={async () => {
          await api.delete("/ai/settings");
          onChange();
        }}
      />
    </Panel>
  );
}

function Tokens() {
  const { data: tokens = [], mutate } = useApi<ApiToken[]>("/tokens");
  const [created, setCreated] = useState("");
  const [deleting, setDeleting] = useState<ApiToken | null>(null);
  const create = useAction(async (form: FormData) => {
    const { token } = await api.post<{ token: string }>("/tokens", { name: form.get("name") });
    setCreated(token);
    await mutate();
  });
  return (
    <Panel title="Command line tokens">
      <p className="text-muted">
        For <code>sentinel push</code>, which sends a local folder to an uploaded repository.
      </p>
      {tokens.length > 0 && (
        <ul className="mt-4 divide-y border-y text-xs">
          {tokens.map((token) => (
            <li key={token.id} className="flex items-center justify-between gap-4 py-2.5">
              <span className="min-w-0">
                {token.name} <span className="narrow text-muted">{token.prefix}…</span>
                <span className="block text-muted">{token.last_used_at ? `Last used ${formatDate(token.last_used_at)}` : "Never used"}</span>
              </span>
              <Button size="sm" variant="quiet" onClick={() => setDeleting(token)} aria-label={`Delete token ${token.name}`}>
                Delete
              </Button>
            </li>
          ))}
        </ul>
      )}
      <form className="mt-5 space-y-4" onSubmit={submitWith(create.run, true)}>
        <FormError message={create.error} />
        <Field label="Name of the new token">{(p) => <Input name="name" required maxLength={100} placeholder="Laptop" {...p} />}</Field>
        <Button type="submit" busy={create.busy}>
          Create token
        </Button>
      </form>
      <Dialog open={created !== ""} onOpenChange={() => setCreated("")} title="Copy your token" description="It is shown only once.">
        <Input readOnly value={created} aria-label="New token" onFocus={(e) => e.target.select()} />
        <Button
          variant="primary"
          className="mt-4 w-full"
          onClick={() =>
            navigator.clipboard.writeText(created).then(
              () => toast.success("Token copied"),
              () => toast.error("Select the text and copy it"),
            )
          }
        >
          Copy token
        </Button>
      </Dialog>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete ${deleting?.name ?? "token"}?`}
        description="Anything that uses it stops working right away."
        action="Delete token"
        onConfirm={async () => {
          await api.delete(`/tokens/${deleting?.id}`);
          await mutate();
        }}
      />
    </Panel>
  );
}

function DeleteAccount({ user }: { user: User }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const remove = useAction(async (form: FormData) => {
    await api.post("/auth/delete-account", { email: form.get("email") });
    router.replace("/");
    await forgetEverything();
  });
  return (
    <Panel title="Delete account">
      <p className="text-muted">Removes your account with every repository, analysis and finding in it.</p>
      <Button variant="danger" className="mt-4" onClick={() => setOpen(true)}>
        Delete account
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title="Delete your account?" description={`This cannot be undone. Type ${user.email} to confirm.`}>
        <form className="space-y-4" onSubmit={submitWith(remove.run)}>
          <FormError message={remove.error} />
          <Field label="Email">{(p) => <Input name="email" type="email" required autoComplete="off" {...p} />}</Field>
          <Button type="submit" variant="danger" className="w-full" busy={remove.busy}>
            Delete account
          </Button>
        </form>
      </Dialog>
    </Panel>
  );
}
