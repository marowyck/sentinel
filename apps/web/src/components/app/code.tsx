import { cn } from "@/lib/utils";

/** Source with line numbers. Text only, so analysed code is never interpreted. */
export function Code({ start, lines, from, to, label }: { start: number; lines: string[]; from: number; to: number; label: string }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="overflow-x-auto py-2">
      <pre className="narrow w-max min-w-full text-xs leading-5">
        {lines.map((text, index) => {
          const line = start + index;
          const marked = line >= from && line <= to;
          return (
            <div key={line} className={cn("flex border-l-2 pr-4", marked ? "border-ink bg-raised" : "border-transparent text-muted")}>
              <span aria-hidden className="figures w-14 shrink-0 select-none pr-4 text-right text-muted">
                {line}
              </span>
              <code>{text || " "}</code>
            </div>
          );
        })}
      </pre>
    </div>
  );
}
