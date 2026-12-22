import type { Score } from "@/lib/types";
import { cn, label } from "@/lib/utils";

const TICKS = 60;

/** Health score as an instrument dial. */
export function ScoreDial({ score, className }: { score: Partial<Score>; className?: string }) {
  const value = score.value ?? null;
  return (
    <div className={cn("relative aspect-square", className)}>
      <svg viewBox="0 0 200 200" className="glow size-full" role="img" aria-label={value === null ? "No health score" : `Health score ${value} of 100, grade ${score.grade}`}>
        {Array.from({ length: TICKS + 1 }, (_, i) => {
          const angle = (135 + (i / TICKS) * 270) * (Math.PI / 180);
          const lit = value !== null && (i / TICKS) * 100 <= value;
          const inner = lit ? 78 : 86;
          return (
            <line
              key={i}
              x1={(100 + Math.cos(angle) * inner).toFixed(2)}
              y1={(100 + Math.sin(angle) * inner).toFixed(2)}
              x2={(100 + Math.cos(angle) * 94).toFixed(2)}
              y2={(100 + Math.sin(angle) * 94).toFixed(2)}
              stroke={lit ? "var(--color-ink)" : "var(--color-edge)"}
              strokeWidth={lit ? 2.5 : 1}
            />
          );
        })}
        <circle cx={100} cy={100} r={66} fill="none" stroke="var(--color-line)" strokeDasharray="1 4" />
      </svg>
      <div aria-hidden className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="dot text-6xl leading-none">{value ?? "--"}</span>
        <span className="mt-1 text-xs text-muted">{score.grade ? `Grade ${score.grade}` : "No score"}</span>
      </div>
    </div>
  );
}

export function ScoreTable({ score }: { score: Partial<Score> }) {
  return (
    <div className="space-y-3 text-xs">
      {score.components?.map((part) => (
        <div key={part.name}>
          <div className="flex justify-between gap-3">
            <span>
              {label(part.name)} <span className="text-muted">weight {part.weight}</span>
            </span>
            <span className="figures">{part.score === null ? "not measured" : Math.round(part.score)}</span>
          </div>
          <div className="mt-1.5 h-1 bg-raised">
            {part.score !== null && <div className="h-full rounded-r-lg bg-ink" style={{ width: `${part.score}%` }} />}
          </div>
          <p className="narrow mt-1 text-[11px] text-muted">{part.detail}</p>
        </div>
      ))}
      {score.cap && (
        <p className="border-l-2 border-high pl-3">
          Limited to {score.cap.limit}: {score.cap.reason}.
        </p>
      )}
    </div>
  );
}
