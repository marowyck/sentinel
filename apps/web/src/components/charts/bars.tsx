import Link from "next/link";
import { SEVERITIES, type Severity } from "@/lib/types";
import { formatNumber, label } from "@/lib/utils";
import { SeverityIcon } from "../ui/marks";

export interface Bar {
  key: string;
  label: string;
  value: number;
  note?: string;
  href?: string;
}

/** Ranked magnitudes. The value is always printed, so no axis is needed. */
export function Bars({ items, unit }: { items: Bar[]; unit: string }) {
  const top = Math.max(...items.map((i) => i.value), 1);
  return (
    <ol className="space-y-3">
      {items.map((item) => (
        <li key={item.key} title={`${item.label}: ${formatNumber(item.value)} ${unit}`}>
          <div className="flex justify-between gap-4 text-xs">
            {item.href ? (
              <Link href={item.href} className="narrow min-w-0 truncate underline-offset-4 hover:underline" dir="rtl">
                <bdi>{item.label}</bdi>
              </Link>
            ) : (
              <span className="narrow min-w-0 truncate" dir="rtl">
                <bdi>{item.label}</bdi>
              </span>
            )}
            <span className="figures shrink-0">
              {formatNumber(item.value)}
              {item.note && <span className="text-muted"> {item.note}</span>}
            </span>
          </div>
          <div className="mt-1.5 h-1 bg-raised">
            <div className="h-full rounded-r-lg bg-ink" style={{ width: `${(item.value / top) * 100}%` }} />
          </div>
        </li>
      ))}
    </ol>
  );
}

export function SeverityBars({ counts, href }: { counts: Partial<Record<Severity, number>>; href?: (s: Severity) => string }) {
  const top = Math.max(...SEVERITIES.map((s) => counts[s] ?? 0), 1);
  return (
    <ul className="space-y-2.5">
      {SEVERITIES.map((severity) => {
        const count = counts[severity] ?? 0;
        const row = (
          <>
            <span className="flex items-center gap-2">
              <SeverityIcon severity={severity} />
              {label(severity)}
            </span>
            <span className="h-2 bg-raised">
              <span className="block h-full rounded-r-lg" style={{ width: `${(count / top) * 100}%`, background: `var(--color-${severity})` }} />
            </span>
            <span className="figures text-right">{formatNumber(count)}</span>
          </>
        );
        const layout = "grid grid-cols-[6.5rem_1fr_3rem] items-center gap-3 text-xs";
        return (
          <li key={severity}>
            {href ? (
              <Link href={href(severity)} className={`${layout} hover:bg-raised`}>
                {row}
              </Link>
            ) : (
              <div className={layout}>{row}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
