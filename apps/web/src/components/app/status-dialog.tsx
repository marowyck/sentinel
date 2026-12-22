"use client";

import { useState } from "react";
import { STATUSES, type Status } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Field, FormError, Select, Textarea } from "../ui/field";
import { useAction } from "../ui/use-action";

const NEEDS_REASON: Status[] = ["ignored", "false_positive"];

export function StatusDialog({
  open,
  onOpenChange,
  current,
  title,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  current?: Status;
  title: string;
  onSubmit: (status: Status, note: string) => Promise<unknown>;
}) {
  const [status, setStatus] = useState<Status>(current === "open" || !current ? "in_progress" : "open");
  const required = NEEDS_REASON.includes(status);
  const submit = useAction(async (form: FormData) => {
    await onSubmit(status, String(form.get("note") ?? ""));
    onOpenChange(false);
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={title}>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void submit.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={submit.error} />
        <Field label="Status">
          {(props) => (
            <Select value={status} onChange={(e) => setStatus(e.target.value as Status)} {...props}>
              {STATUSES.filter((s) => s !== current).map((s) => (
                <option key={s} value={s}>
                  {label(s)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={required ? "Reason" : "Note (optional)"} hint={required ? "Kept in the history of the finding" : undefined}>
          {(props) => <Textarea name="note" required={required} minLength={required ? 3 : undefined} maxLength={500} {...props} />}
        </Field>
        <Button type="submit" variant="primary" className="w-full" busy={submit.busy}>
          Save status
        </Button>
      </form>
    </Dialog>
  );
}
