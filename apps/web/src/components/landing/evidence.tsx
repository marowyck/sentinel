import { selfScan } from "@/lib/self-scan";
import { cn } from "@/lib/utils";
import { Heading, Section } from "./section";

const { origin, thresholds } = selfScan;

const KINDS = [
  {
    title: "Measured",
    label: "Deterministic",
    text: "Counted or matched exactly. Run it twice and you get the same answer.",
    example: `This function has 23 independent paths. The limit is ${thresholds.cyclomatic}.`,
    effect: "Counts in full",
    figure: <Paths />,
  },
  {
    title: "Inferred",
    label: "Heuristic",
    text: "Read from the shape of the code. Usually right, sometimes not, so it carries a confidence.",
    example: "Nothing uses this function. It may be dead code.",
    effect: "Counts for half, times its confidence",
    figure: <Confidence />,
  },
  {
    title: "Suggested",
    label: "AI",
    text: "Written by a language model, only when you ask and only after you see what will be sent.",
    example: "Splitting this service by responsibility could make it easier to test.",
    effect: "Never counts",
    figure: <Haze />,
  },
];

export function Evidence() {
  return (
    <Section id="evidence" name="Three kinds of evidence" note={`${origin.deterministic} measured and ${origin.heuristic} inferred in Sentinel`}>
      <Heading text="Most tools mix facts with guesses. Here every finding is labelled, from the list to the exported report.">A guess is never dressed up as a fact.</Heading>
      <ul className="mt-14 grid gap-5 lg:grid-cols-3">
        {KINDS.map((kind, i) => {
          const solid = i === 1;
          return (
            <li key={kind.title} className={cn("flex flex-col rounded-md border p-5 sm:p-6", solid ? "signal border-phosphor" : "bg-panel")}>
              <div className={cn("h-56 overflow-hidden", !solid && "border")}>{kind.figure}</div>
              <h3 className={cn("display mt-6 border-t pt-6 text-3xl", solid && "border-ground/40")}>{kind.title}</h3>
              <p className={cn("tag mt-2", !solid && "text-muted")}>{kind.label}</p>
              <p className="mt-5">{kind.text}</p>
              <p className={cn("mb-8 mt-5 border-l pl-4", solid ? "border-ground" : "border-edge text-muted")}>{kind.example}</p>
              <p className="tag mt-auto">{kind.effect}</p>
            </li>
          );
        })}
      </ul>
    </Section>
  );
}

/** Branches of a function on a grid, all of them countable. */
function Paths() {
  const ends = Array.from({ length: 12 }, (_, i) => 14 + i * 16);
  return (
    <svg aria-hidden viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice" fill="none" stroke="currentColor" className="size-full">
      <path d={`${Array.from({ length: 21 }, (_, i) => `M${i * 16} 0V200`).join("")}${Array.from({ length: 13 }, (_, i) => `M0 ${i * 16 + 4}H320`).join("")}`} className="text-line" />
      {ends.map((y) => (
        <g key={y}>
          <path d={`M32 100H72L${120 + Math.abs(100 - y) * 0.5} ${y}H288`} />
          <rect x="286" y={y - 2.5} width="5" height="5" fill="currentColor" stroke="none" />
        </g>
      ))}
      <rect x="26" y="94" width="12" height="12" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** The multiplier of a heuristic finding, set large. */
function Confidence() {
  return (
    <div aria-hidden className="flex h-full items-center justify-between gap-6">
      <span className="display -ml-1 text-[8.5rem] leading-none">.5</span>
      <span className="tag text-right leading-loose">
        points
        <br />× {selfScan.score_method.heuristic_factor}
        <br />× confidence
      </span>
    </div>
  );
}

/** A fixed sequence, so the server and the browser draw the same dots. */
function haze(count: number): string {
  let seed = 7;
  const next = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  return Array.from({ length: count }, () => {
    const angle = next() * Math.PI * 2;
    const radius = (next() + next() + next()) / 3;
    return `M${(160 + Math.cos(angle) * radius * 190).toFixed(1)} ${(100 + Math.sin(angle) * radius * 115).toFixed(1)}h1.2`;
  }).join("");
}
const HAZE = haze(1500);

/** Dots that thin out: something is there, but no edge can be drawn. */
function Haze() {
  return (
    <svg aria-hidden viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice" fill="none" stroke="currentColor" strokeWidth={1.3} className="size-full">
      <path d={HAZE} />
    </svg>
  );
}
