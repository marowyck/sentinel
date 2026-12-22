"use client";

import { toast } from "sonner";
import { REPOSITORY_URL } from "@/lib/self-scan";
import { Circuit } from "../micro/marks";
import { Button } from "../ui/button";
import { Heading, Section } from "./section";

const WAYS = [
  {
    title: "The whole system",
    text: "Web, API, workers, database and scanners.",
    lines: [`git clone ${REPOSITORY_URL}`, "cd sentinel", "./scripts/setup.sh", "docker compose up --build"],
  },
  {
    title: "Only the command line",
    text: "Good for CI. It fails the build at the severity you choose.",
    lines: [`pip install "git+${REPOSITORY_URL}#subdirectory=packages/engine"`, "sentinel scan . --fail-on high"],
  },
];

async function copy(lines: string[]) {
  try {
    await navigator.clipboard.writeText(lines.join("\n"));
    toast.success("Commands copied");
  } catch {
    toast.error("Select the text and copy it");
  }
}

export function Install() {
  return (
    <Section id="install">
      <div className="grid items-end gap-10 lg:grid-cols-[1.4fr_1fr]">
        <Heading text="Your code stays on the machine that runs it. An AI provider is optional, and off until you add a key.">Running in four commands.</Heading>
        <Circuit className="hidden w-full max-w-md justify-self-end lg:block" />
      </div>
      <div className="mt-14 grid gap-6 lg:grid-cols-2">
        {WAYS.map(({ title, text, lines }) => (
          <div key={title} className="flex min-w-0 flex-col border bg-panel">
            <div className="flex items-start justify-between gap-4 p-5">
              <div>
                <h3 className="font-medium">{title}</h3>
                <p className="mt-1 text-xs text-muted">{text}</p>
              </div>
              <Button size="sm" onClick={() => copy(lines)} aria-label={`Copy commands: ${title}`}>
                Copy
              </Button>
            </div>
            <pre tabIndex={0} aria-label={`Commands: ${title}`} className="narrow flex-1 overflow-x-auto border-t bg-ground p-5 text-xs leading-6">
              {lines.join("\n")}
            </pre>
          </div>
        ))}
      </div>
    </Section>
  );
}
