import { cn } from "@/lib/utils";

/** A small lamp. Always next to text or a pressed state, never the only sign. */
export function Led({ on, className }: { on: boolean; className?: string }) {
  return <span aria-hidden className={cn("size-1.5 shrink-0 rounded-full", on ? "bg-phosphor shadow-[0_0_7px_1px_var(--color-phosphor)]" : "bg-edge", className)} />;
}

/** Housing of an instrument: a bevelled body with a dark screen set into it. */
export function Device({ name, note, children, className, controls }: { name: string; note?: React.ReactNode; children: React.ReactNode; className?: string; controls?: React.ReactNode }) {
  return (
    <div className={cn("body flex min-w-0 flex-col rounded-2xl p-3", className)}>
      <div className="tag flex items-center justify-between gap-3 px-1.5 pb-2.5 pt-0.5">
        <span className="flex items-center gap-2">
          <Led on />
          {name}
        </span>
        <span className="text-muted">{note}</span>
      </div>
      <div className="screen relative min-h-0 min-w-0 flex-1 overflow-hidden rounded-lg">{children}</div>
      {controls && <div className="pt-3">{controls}</div>}
    </div>
  );
}

/** A physical key that stays down while it is active. */
export function Key({ on, className, children, ...props }: React.ComponentProps<"button"> & { on: boolean }) {
  return (
    <button type="button" aria-pressed={on} data-on={on || undefined} className={cn("key flex items-center justify-center gap-2 rounded-md px-3 py-2 text-[11px]", className)} {...props}>
      {children}
    </button>
  );
}
