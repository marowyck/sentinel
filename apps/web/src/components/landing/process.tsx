import { selfScan, totalFindings } from "@/lib/self-scan";
import { Funnel } from "../micro/marks";
import { Number } from "./number";
import { Heading, Section } from "./section";

const { summary, graph, score } = selfScan;

const STEPS = [
  { value: summary.files, unit: "files listed", text: "Clones a GitHub repository or opens a ZIP. Nothing is installed and nothing runs." },
  { value: summary.functions, unit: "functions measured", text: "Parses each file into a syntax tree and counts paths, nesting and size." },
  { value: graph.edges.length, unit: "imports resolved", text: "Follows every import to its file, then looks for cycles and coupling." },
  { value: totalFindings, unit: "findings", text: "Applies the rules and three security scanners. Each result keeps its line and its reason." },
  { value: score.value ?? 0, unit: "health score", text: "Adds it up with a public formula, so you can check the number by hand." },
];

export function Process() {
  return (
    <Section id="process">
      <Heading text="The figures come from Sentinel reading its own repository.">Source goes in. Evidence comes out.</Heading>
      <div className="mt-16 grid items-center gap-x-16 gap-y-12 lg:grid-cols-[1fr_1.1fr]">
        <Funnel className="mx-auto w-full max-w-xl" title="Funnel: a wide input narrows through the engine and widens into results" />
        <ol className="divide-y border-y">
          {STEPS.map(({ value, unit, text }) => (
            <li key={unit} className="grid gap-x-8 gap-y-2 py-5 sm:grid-cols-[11rem_1fr] sm:items-center">
              <p>
                <span className="dot block text-4xl leading-none">
                  <Number value={value} />
                </span>
                <span className="narrow mt-1.5 block text-xs text-muted">{unit}</span>
              </p>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </Section>
  );
}
