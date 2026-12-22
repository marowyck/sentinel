import Link from "next/link";
import { REPOSITORY_URL, selfScan } from "@/lib/self-scan";
import { shortCommit } from "@/lib/utils";
import { Button } from "../ui/button";
import { Reveal } from "./reveal";
import { Terrain } from "./terrain";

export function Closing() {
  return (
    <section className="relative isolate overflow-hidden border-t">
      <Terrain />
      <div className="sheet flex min-h-[44rem] flex-col justify-end py-14">
        <h2 className="display text-[2.6rem] sm:text-7xl xl:text-[7rem]">
          <Reveal text="Your code." /> <br />
          <Reveal text="Your server." /> <br />
          <Reveal text="Your call." />
        </h2>
        <div className="mt-10 flex flex-wrap items-end justify-between gap-8">
          <p className="max-w-md">Sentinel is Apache 2.0 and runs wherever Docker does. Read the rules, change the limits, write your own.</p>
          <div className="flex flex-wrap gap-3">
            <Button asChild variant="primary" size="lg">
              <Link href="/register">Audit a repository</Link>
            </Button>
            <Button asChild size="lg" className="bg-ground">
              <a href={REPOSITORY_URL}>Read the source</a>
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}

export function Footer() {
  const docs = `${REPOSITORY_URL}/blob/main`;
  const links = [
    [`${docs}/docs/rules.md`, "Rules"],
    [`${docs}/docs/health-score.md`, "Health score"],
    [`${docs}/docs/api.md`, "API"],
    [`${docs}/SECURITY.md`, "Security policy"],
    [`${docs}/CONTRIBUTING.md`, "Contributing"],
    [`${docs}/LICENSE`, "Licence"],
  ];
  return (
    <footer className="signal">
      <div className="sheet flex flex-wrap justify-between gap-x-10 gap-y-5 py-8 text-xs">
        <ul className="tag flex flex-wrap gap-x-7 gap-y-3">
          {links.map(([href, text]) => (
            <li key={href}>
              <a href={href} className="underline-offset-4 hover:underline">
                {text}
              </a>
            </li>
          ))}
        </ul>
        <p>
          Numbers on this page: Sentinel {selfScan.engine_version} on its own code, commit{" "}
          <a href={`${REPOSITORY_URL}/commit/${selfScan.commit}`} className="underline underline-offset-4">
            {shortCommit(selfScan.commit)}
          </a>
        </p>
      </div>
    </footer>
  );
}
