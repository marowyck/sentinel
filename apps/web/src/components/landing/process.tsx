"use client";

import { useEffect, useRef, useState } from "react";
import { selfScan, totalFindings } from "@/lib/self-scan";
import { cn, formatNumber } from "@/lib/utils";
import { Device } from "../ui/device";
import { SCREENS } from "./screens";

const { summary, graph, score } = selfScan;

const STEPS = [
  { title: "Open the source", text: "Clones a GitHub repository or opens a ZIP. Nothing is installed and nothing runs.", reading: `${formatNumber(summary.files)} files` },
  { title: "Measure every function", text: "Parses each file into a syntax tree and counts paths, nesting and size.", reading: `${formatNumber(summary.functions)} functions` },
  { title: "Follow the imports", text: "Resolves every import to its file, then looks for cycles and coupling.", reading: `${formatNumber(graph.edges.length)} imports` },
  { title: "Apply the rules", text: "Each result keeps its line, its reason and what to do about it.", reading: `${formatNumber(totalFindings)} findings` },
  { title: "Run the scanners", text: "Looks for secrets, known vulnerabilities and dangerous patterns, and says so if one could not run.", reading: `${selfScan.tools.length} scanners` },
  { title: "Add it up", text: "One score from a public formula, so you can check the number by hand.", reading: `Score ${score.value ?? "n/a"}` },
];

/** Scrolling through the section moves through the steps, on screens wide enough to hold it still. */
export function Process() {
  const track = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState(0);
  const active = Math.min(STEPS.length - 1, Math.floor(position));
  const Screen = SCREENS[active];

  useEffect(() => {
    const wide = window.matchMedia("(min-width: 64rem)");
    const read = () => {
      const box = track.current?.getBoundingClientRect();
      if (!box || !wide.matches) return;
      const travelled = -box.top / (box.height - window.innerHeight);
      setPosition(Math.min(0.999, Math.max(0, travelled)) * STEPS.length);
    };
    read();
    window.addEventListener("scroll", read, { passive: true });
    window.addEventListener("resize", read);
    return () => {
      window.removeEventListener("scroll", read);
      window.removeEventListener("resize", read);
    };
  }, []);

  function choose(step: number) {
    const box = track.current?.getBoundingClientRect();
    if (box && window.matchMedia("(min-width: 64rem)").matches) {
      const length = box.height - window.innerHeight;
      window.scrollTo({ top: window.scrollY + box.top + ((step + 0.15) / STEPS.length) * length });
    } else setPosition(step);
  }

  return (
    <section id="process" className="border-t">
      <div ref={track} className="lg:h-[430vh]">
        <div className="sheet grid gap-y-10 py-16 lg:sticky lg:top-0 lg:h-dvh lg:grid-cols-[25rem_minmax(0,1fr)] lg:py-0">
          <div className="flex flex-col justify-center lg:border-r lg:pr-10 lg:pt-16">
            <h2 className="display text-[2rem] sm:text-4xl lg:text-[1.75rem]">
              Source goes in. <br />
              Evidence comes out.
            </h2>
            <ol className="mt-9 border-t">
              {STEPS.map((step, i) => (
                <li key={step.title} className="relative border-b">
                  <button type="button" aria-expanded={i === active} onClick={() => choose(i)} className={cn("tag grid w-full grid-cols-[2.25rem_1fr] py-3.5 text-left", i === active ? "text-ink" : "text-muted hover:text-ink")}>
                    <span className={cn("figures", i === active && "text-phosphor")}>{String(i + 1).padStart(2, "0")}</span>
                    {step.title}
                  </button>
                  {i === active && (
                    <>
                      <p className="pb-4 pl-9 pr-2 text-xs leading-relaxed text-muted">{step.text}</p>
                      <span aria-hidden className="absolute -bottom-px left-0 hidden h-px bg-phosphor lg:block" style={{ width: `${(position - active) * 100}%` }} />
                    </>
                  )}
                </li>
              ))}
            </ol>
          </div>
          <div className="flex min-w-0 items-center justify-center lg:pl-10 lg:pt-16">
            <Device name={STEPS[active].title} note={STEPS[active].reading} className="h-[30rem] w-full max-w-3xl sm:h-[34rem] lg:h-[min(38rem,calc(100dvh-10rem))]">
              <div key={active} className="develop absolute inset-0">
                <Screen />
              </div>
            </Device>
          </div>
        </div>
      </div>
    </section>
  );
}
