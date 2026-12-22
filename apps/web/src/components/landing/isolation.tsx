"use client";

import dynamic from "next/dynamic";
import { Heading, Section } from "./section";

const Radar = dynamic(() => import("../reactbits/Radar"), { ssr: false });

const FACTS = [
  ["Never runs your code", "No installs, no build scripts, no git hooks. Files are read as text and that is all."],
  ["Works in a sealed container", "No root, no extra privileges, a read-only system, and limits on memory, processor and time."],
  ["Hides secrets at once", "A key found in your code is masked before it is saved, shown, exported or sent anywhere."],
  ["Refuses hostile archives", "Path tricks, links and zip bombs are rejected before anything is written."],
  ["Admits what it missed", "If a scanner fails, the analysis is marked partial. It never shows zero for something it did not check."],
];

export function Isolation() {
  return (
    <Section>
      <div className="grid items-center gap-14 lg:grid-cols-[1fr_1.15fr]">
        <div aria-hidden className="relative mx-auto aspect-square w-full max-w-lg">
          <Radar color="#e4eee2" backgroundColor="#191a19" targets={0} speed={0.35} ringCount={5} spokeCount={12} ticks mouseInteraction={false} dpr={1.5} className="size-full" />
        </div>
        <div>
          <Heading>It treats every repository as hostile.</Heading>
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
