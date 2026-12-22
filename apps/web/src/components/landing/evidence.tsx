"use client";

import { useState } from "react";
import type { Origin } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Discs } from "../micro/marks";
import { OriginMark } from "../ui/marks";
import { Heading, Section } from "./section";

const KINDS: { origin: Origin; title: string; text: string; example: string; effect: string }[] = [
  {
    origin: "deterministic",
    title: "Measured",
    text: "Counted or matched exactly. Run it twice and you get the same answer.",
    example: "This function has 23 independent paths. The limit is 10.",
    effect: "Counts in full towards the score",
  },
  {
    origin: "heuristic",
    title: "Inferred",
    text: "Read from the shape of the code. Usually right, sometimes not, so it carries a confidence.",
    example: "Nothing imports this function. It may be dead code.",
    effect: "Counts for half, times its confidence",
  },
  {
    origin: "ai",
    title: "Suggested",
    text: "Written by a language model, only when you ask and only after you see what will be sent.",
    example: "Splitting this service by responsibility could make it easier to test.",
    effect: "Never counts",
  },
];

export function Evidence() {
  const [active, setActive] = useState(0);
  return (
    <Section id="evidence">
      <Heading text="Most tools mix facts with guesses. Here every finding is labelled, from the list to the exported report.">
        A guess is never dressed up as a fact.
      </Heading>
      <div className="mt-14 grid items-center gap-12 lg:grid-cols-[1.3fr_1fr]">
        <ul className="space-y-3">
          {KINDS.map((kind, i) => (
            <li key={kind.origin}>
              <button
                type="button"
                aria-pressed={active === i}
                onClick={() => setActive(i)}
                onMouseEnter={() => setActive(i)}
                onFocus={() => setActive(i)}
                className={cn("block w-full border p-5 text-left transition-colors sm:p-6", active === i ? "border-ink bg-panel" : "border-line")}
              >
                <span className="flex flex-wrap items-center justify-between gap-3">
                  <span className="wide text-lg font-medium">{kind.title}</span>
                  <OriginMark origin={kind.origin} />
                </span>
                <span className="mt-3 block text-muted">{kind.text}</span>
                <span className="mt-4 block border-l border-edge pl-4">{kind.example}</span>
                <span className="narrow mt-4 block text-xs text-muted">{kind.effect}</span>
              </button>
            </li>
          ))}
        </ul>
        <Discs active={active} className="mx-auto w-full max-w-md" title="Three discs, one for each kind of evidence" />
      </div>
    </Section>
  );
}
