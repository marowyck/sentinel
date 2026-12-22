import { selfScan } from "@/lib/self-scan";
import { SEVERITIES } from "@/lib/types";
import { ScoreDial, ScoreTable } from "../charts/score";
import { Frame } from "../micro/frame";
import { SeverityMark } from "../ui/marks";
import { Heading, Section } from "./section";

const { score, score_method: method } = selfScan;

export function ScoreSection() {
  return (
    <Section id="score">
      <Heading text="Seven parts, each with a fixed weight. A part that could not be measured is left out instead of counting as perfect or as zero.">
        A score you can work out on paper.
      </Heading>
      <div className="mt-20 grid gap-x-16 gap-y-20 lg:grid-cols-[1fr_1.2fr]">
        <div>
          <Frame className="mx-auto max-w-sm p-0">
            <ScoreDial score={score} className="p-6" />
          </Frame>
          <p className="mt-10 text-center text-xs text-muted">Sentinel, scored by Sentinel</p>
        </div>
        <ScoreTable score={score} />
      </div>
      <div className="mt-16 grid gap-px border bg-line lg:grid-cols-3">
        <div className="bg-panel p-6">
          <h3 className="font-medium">Points per finding</h3>
          <ul className="mt-4 space-y-2 text-xs">
            {SEVERITIES.map((severity) => (
              <li key={severity} className="flex justify-between">
                <SeverityMark severity={severity} />
                <span className="figures">{method.severity_points[severity]}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="bg-panel p-6">
          <h3 className="font-medium">From points to a part</h3>
          <p className="mt-4 border bg-ground px-4 py-3 text-xs">100 * h / (h + points)</p>
          <p className="mt-4 text-xs text-muted">
            Points are counted per thousand lines, so a large project is not punished for its size, and h is the amount that halves a part. Duplication and testing use percentages instead.
          </p>
        </div>
        <div className="bg-panel p-6">
          <h3 className="font-medium">What limits the total</h3>
          <p className="mt-4 text-xs text-muted">
            One proven critical security finding keeps the score at 59 or lower, and a high one at 79, however tidy the rest is. AI suggestions never enter the formula.
          </p>
        </div>
      </div>
    </Section>
  );
}
