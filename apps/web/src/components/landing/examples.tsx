"use client";

import { useState } from "react";
import { selfScan } from "@/lib/self-scan";
import { CATEGORIES } from "@/lib/types";
import { cn, label } from "@/lib/utils";
import { Code } from "../app/code";
import { OriginMark, SeverityIcon, SeverityMark } from "../ui/marks";
import { Heading, Section } from "./section";

const { examples, rules } = selfScan;

export function Examples() {
  const [active, setActive] = useState(0);
  const finding = examples[active];
  return (
    <Section id="rules" name="Findings" note="Real, from its own code">
      <Heading text="We point Sentinel at itself too. These are real findings from that run, with nothing cleaned up for the picture.">
        It does not spare its own code.
      </Heading>
      {finding && (
        <div className="mt-14 grid grid-cols-[minmax(0,1fr)] rounded-md border lg:grid-cols-[22rem_minmax(0,1fr)]">
          <ul className="divide-y border-b lg:border-b-0 lg:border-r">
            {examples.map((item, i) => (
              <li key={item.rule_id}>
                <button
                  type="button"
                  aria-pressed={i === active}
                  onClick={() => setActive(i)}
                  className={cn("flex w-full gap-3 px-5 py-4 text-left hover:bg-raised", i === active && "bg-raised")}
                >
                  <SeverityIcon severity={item.severity} className="mt-1" />
                  <span className="min-w-0">
                    <span className="block">{item.title}</span>
                    <span className="narrow block truncate text-xs text-muted">{item.path}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <div className="min-w-0 bg-panel">
            <div className="border-b p-5">
              <div className="flex flex-wrap items-center gap-4 text-xs">
                <SeverityMark severity={finding.severity} />
                <OriginMark origin={finding.origin} />
                <span className="narrow break-all text-muted">
                  {finding.path}:{finding.start_line}
                </span>
              </div>
              <p className="mt-3">{finding.message.replaceAll("`", "")}</p>
              <p className="mt-2 text-muted">{finding.recommendation}</p>
            </div>
            <Code start={finding.start_line} lines={finding.lines} from={finding.start_line} to={finding.end_line} label={`Source of ${finding.path}`} />
          </div>
        </div>
      )}
      <div className="mt-16">
        <p className="display text-3xl">{rules.length} rules, all documented</p>
        <div className="mt-6 grid gap-x-10 gap-y-9 sm:grid-cols-2 lg:grid-cols-4">
          {CATEGORIES.map((category) => {
            const members = rules.filter((r) => r.category === category);
            return members.length === 0 ? null : (
              <div key={category}>
                <h3 className="tag border-b border-edge pb-2">{label(category)}</h3>
                <ul className="narrow mt-3 space-y-1.5 text-xs text-muted">
                  {members.map((rule) => (
                    <li key={rule.id} className="flex items-baseline gap-2">
                      <span aria-hidden className={cn("size-1.5 shrink-0 border border-ink", rule.origin === "deterministic" && "bg-ink")} />
                      {rule.name}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
        <p className="narrow mt-8 text-xs text-muted">Filled squares are measured rules. Outlined squares are inferred ones. The scanners add their own.</p>
      </div>
    </Section>
  );
}
