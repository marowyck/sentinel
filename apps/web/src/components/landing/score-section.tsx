"use client";

import { useState } from "react";
import { type Cap, CAPS, type Part, total } from "@/lib/score";
import { selfScan } from "@/lib/self-scan";
import { label } from "@/lib/utils";
import { Device, Key, Led } from "../ui/device";
import { Heading, Section } from "./section";

const start: Part[] = selfScan.score.components.map(({ name, weight, score }) => ({ name, weight, score }));
const LIMITS: { cap: Cap; text: string }[] = [
  { cap: "none", text: "None open" },
  { cap: "high", text: "High open" },
  { cap: "critical", text: "Critical open" },
];

/** The published formula, with its inputs on faders. */
export function ScoreSection() {
  const [parts, setParts] = useState(start);
  const [cap, setCap] = useState<Cap>("none");
  const result = total(parts, cap);
  const touched = parts !== start || cap !== "none";
  const set = (name: string, score: number | null) => setParts(parts.map((part) => (part.name === name ? { ...part, score } : part)));

  return (
    <Section id="score" name="Health score" note="Move a fader">
      <Heading text="Seven parts, each with a fixed weight. The desk starts at Sentinel's own result and uses the same formula as the engine.">A score you can take apart.</Heading>
      <Device
        name="Score desk"
        note={touched ? "Your settings" : "Sentinel's own result"}
        className="mt-14"
        controls={
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div role="group" aria-label="Proven security findings" className="flex flex-wrap items-center gap-2">
              <span className="tag mr-2 w-full text-muted sm:w-auto">Security findings</span>
              {LIMITS.map(({ cap: value, text }) => (
                <Key key={value} on={cap === value} onClick={() => setCap(value)}>
                  <Led on={cap === value} />
                  {text}
                </Key>
              ))}
            </div>
            <Key
              on={false}
              aria-pressed={undefined}
              disabled={!touched}
              onClick={() => {
                setParts(start);
                setCap("none");
              }}
            >
              Reset
            </Key>
          </div>
        }
      >
        <div className="grid lg:grid-cols-[17rem_1fr]">
          <div role="status" className="flex flex-col items-center justify-center gap-3 border-b px-6 py-8 text-center lg:border-b-0 lg:border-r">
            <p className="dot text-[7.5rem] leading-[0.8] text-phosphor">{result?.value ?? "--"}</p>
            <p className="tag">{result ? `Grade ${result.grade}` : "Nothing measured"}</p>
            <p className="min-h-10 max-w-52 text-xs text-muted">{cap === "none" ? "No limit applies" : `Held at ${CAPS[cap]} or lower by a proven ${cap} finding`}</p>
          </div>
          <div className="grid gap-x-2 gap-y-1 p-4 sm:grid-cols-7 sm:p-6">
            {parts.map((part) => (
              <Channel key={part.name} part={part} onChange={(score) => set(part.name, score)} />
            ))}
          </div>
        </div>
      </Device>
      <p className="mt-6 max-w-2xl text-xs text-muted">
        A part that could not be measured is left out instead of counting as perfect or as zero. Press the lamp under a fader to switch it off. AI suggestions never enter the formula.
      </p>
    </Section>
  );
}

function Channel({ part, onChange }: { part: Part; onChange: (score: number | null) => void }) {
  const name = label(part.name);
  const on = part.score !== null;
  return (
    <div className="grid grid-cols-[6.5rem_1fr_2.5rem_2.25rem] items-center gap-3 sm:flex sm:flex-col sm:gap-4">
      <span className="narrow text-xs sm:order-4">
        {name} <span className="text-muted sm:block sm:text-center">{part.weight}</span>
      </span>
      <input
        type="range"
        min={0}
        max={100}
        disabled={!on}
        value={part.score ?? 0}
        onChange={(event) => onChange(Number(event.target.value))}
        aria-label={`${name}, weight ${part.weight}`}
        className="fader sm:order-2 sm:h-56 sm:[direction:rtl] sm:[writing-mode:vertical-lr]"
      />
      <span className="figures text-right text-xs sm:order-1">{on ? Math.round(part.score!) : "off"}</span>
      <Key on={on} onClick={() => onChange(on ? null : 100)} aria-label={`Measure ${name.toLowerCase()}`} className="h-8 px-2.5 sm:order-3">
        <Led on={on} />
      </Key>
    </div>
  );
}
