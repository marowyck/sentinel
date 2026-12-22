import { SEVERITIES, type Origin, type Severity, type Status } from "@/lib/types";
import { cn, label } from "@/lib/utils";

const TEXT: Record<Severity, string> = {
  critical: "text-critical",
  high: "text-high",
  medium: "text-medium",
  low: "text-low",
  info: "text-info",
};

/** Each severity has its own shape, so colour is never the only cue. */
export function SeverityIcon({ severity, className }: { severity: Severity; className?: string }) {
  return (
    <svg viewBox="0 0 12 12" aria-hidden className={cn("size-3 shrink-0", TEXT[severity], className)} fill="currentColor">
      {severity === "critical" && <path d="M6 0l6 6-6 6-6-6z" />}
      {severity === "high" && <path d="M6 1l6 10H0z" />}
      {severity === "medium" && <path d="M1 1h10v10H1z" />}
      {severity === "low" && <circle cx="6" cy="6" r="5" />}
      {severity === "info" && <circle cx="6" cy="6" r="4.25" fill="none" stroke="currentColor" strokeWidth="1.5" />}
    </svg>
  );
}

export function SeverityMark({ severity }: { severity: Severity }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <SeverityIcon severity={severity} />
      {label(severity)}
    </span>
  );
}

const ORIGIN: Record<Origin, { text: string; style: string; title: string }> = {
  deterministic: { text: "Deterministic", style: "border-solid border-edge", title: "Measured or matched exactly" },
  heuristic: { text: "Heuristic", style: "border-dashed border-muted", title: "Inferred. Treat it as a lead to check" },
  ai: { text: "AI suggestion", style: "border-dotted border-ink bg-ink text-ground", title: "Written by a language model" },
};

export function OriginMark({ origin, confidence }: { origin: Origin; confidence?: number }) {
  const { text, style, title } = ORIGIN[origin];
  return (
    <span title={title} className={cn("narrow inline-flex whitespace-nowrap rounded-sm border px-1.5 py-px text-[11px]", style)}>
      {text}
      {confidence !== undefined && confidence < 1 && ` ${Math.round(confidence * 100)}%`}
    </span>
  );
}

export function StatusText({ status }: { status: Status }) {
  const closed = status !== "open" && status !== "in_progress";
  return <span className={cn("whitespace-nowrap", closed && "text-muted")}>{label(status)}</span>;
}

/** Counts per severity as one line of icons and numbers. */
export function SeverityCounts({ counts }: { counts: Partial<Record<Severity, number>> }) {
  const present = SEVERITIES.filter((s) => counts[s]);
  if (present.length === 0) return <span className="text-muted">None</span>;
  return (
    <span className="inline-flex flex-wrap gap-x-3 gap-y-1">
      {present.map((severity) => (
        <span key={severity} className="figures inline-flex items-center gap-1.5" title={label(severity)}>
          <SeverityIcon severity={severity} />
          <span className="sr-only">{severity}</span>
          {counts[severity]}
        </span>
      ))}
    </span>
  );
}
