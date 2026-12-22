import { Chamber } from "../micro/marks";
import { Section } from "./section";

const FACTS = [
  ["Never runs your code", "No installs, no build scripts, no git hooks. Files are read as text and that is all."],
  ["Works in a sealed container", "No root, no extra privileges, a read-only system, and limits on memory, processor and time."],
  ["Hides secrets at once", "A key found in your code is masked before it is saved, shown, exported or sent anywhere."],
  ["Refuses hostile archives", "Path tricks, links and zip bombs are rejected before anything is written."],
  ["Admits what it missed", "If a scanner fails, the analysis is marked partial. It never shows zero for something it did not check."],
];

export function Isolation() {
  return (
    <Section name="Isolation" note="Every repository is hostile">
      <div className="grid items-center gap-14 lg:grid-cols-[1fr_1.15fr]">
        <Chamber className="mx-auto w-full max-w-lg" title="A file inside four walls whose openings never line up" />
        <div>
          <h2 className="display text-[2rem] sm:text-5xl">Your code is read. Never run.</h2>
          <dl className="mt-10 divide-y border-y">
            {FACTS.map(([title, text]) => (
              <div key={title} className="grid gap-x-8 gap-y-1 py-4 sm:grid-cols-[13rem_1fr]">
                <dt className="font-medium">{title}</dt>
                <dd className="text-muted">{text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </Section>
  );
}
