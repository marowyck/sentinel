"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, refresh, useUser } from "@/lib/api";
import type { Repository } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Check, Field, FormError, Input } from "../ui/field";
import { useAction } from "../ui/use-action";

export function AddRepository({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const router = useRouter();
  const user = useUser().data;
  const [source, setSource] = useState<"github" | "upload">("github");

  const submit = useAction(async (form: FormData) => {
    const repository =
      source === "github"
        ? await api.post<Repository>("/repositories", {
            url: form.get("url"),
            branch: form.get("branch") || null,
            private: form.get("private") === "on",
          })
        : await api.post<Repository>("/repositories/upload", form);
    await refresh("/repositories", "/overview");
    onOpenChange(false);
    router.push(`/repositories/${repository.id}`);
  });

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Add repository"
      description="Sentinel reads the source as text. It never installs dependencies or runs the code."
    >
      <div role="tablist" aria-label="Source" className="mb-5 grid grid-cols-2 border">
        {(["github", "upload"] as const).map((value) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={source === value}
            onClick={() => setSource(value)}
            className={cn("h-9 text-xs", source === value ? "bg-ink text-ground" : "text-muted hover:text-ink")}
          >
            {value === "github" ? "GitHub address" : "ZIP file"}
          </button>
        ))}
      </div>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void submit.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={submit.error} />
        {source === "github" ? (
          <>
            <Field label="Repository address">
              {(props) => <Input name="url" type="url" required placeholder="https://github.com/owner/name" {...props} />}
            </Field>
            <Field label="Branch" hint="Leave empty for the default branch">
              {(props) => <Input name="branch" maxLength={200} {...props} />}
            </Field>
            {user?.github_private ? (
              <Check name="private" label="This repository is private" />
            ) : (
              <p className="text-xs text-muted">
                Private repository?{" "}
                <Link href="/settings#github" className="text-ink underline underline-offset-4">
                  Connect GitHub in Settings
                </Link>
              </p>
            )}
          </>
        ) : (
          <>
            <Field label="Name">{(props) => <Input name="name" required maxLength={100} {...props} />}</Field>
            <Field label="ZIP file" hint="Up to 100 MB. Leave out node_modules and build output.">
              {(props) => <Input name="file" type="file" accept=".zip,application/zip" required className="h-auto py-2" {...props} />}
            </Field>
          </>
        )}
        <Button type="submit" variant="primary" className="w-full" busy={submit.busy}>
          {submit.busy && source === "upload" ? "Uploading" : "Add and analyse"}
        </Button>
      </form>
    </Dialog>
  );
}
