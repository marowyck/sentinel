import { cn } from "@/lib/utils";

const TICKS = [0, 1, 2, 3, 4, 5, 6, 7];

/** Instrument frame with rulers on every side, like the plates in a technical atlas. */
export function Frame({
  children,
  className,
  rulers = true,
}: {
  children: React.ReactNode;
  className?: string;
  rulers?: boolean;
}) {
  return (
    <div className={cn("relative", className)}>
      {rulers && <Rulers />}
      <div className="ticks relative h-full border border-edge/70">{children}</div>
    </div>
  );
}

function Rulers() {
  return (
    <div aria-hidden className="text-muted">
      {["-top-5", "-bottom-5"].map((side) => (
        <div key={side} className={cn("narrow absolute inset-x-0 flex justify-between text-[9px]", side)}>
          {TICKS.map((tick) => (
            <span key={tick}>{tick}.0</span>
          ))}
        </div>
      ))}
      {["-left-7", "-right-7"].map((side) => (
        <div key={side} className={cn("narrow absolute inset-y-0 hidden flex-col justify-between text-[9px] sm:flex", side)}>
          {TICKS.map((tick) => (
            <span key={tick}>{tick}.0</span>
          ))}
        </div>
      ))}
    </div>
  );
}
