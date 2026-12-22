import Link from "next/link";
import { REPOSITORY_URL, selfScan } from "@/lib/self-scan";
import { shortCommit } from "@/lib/utils";
import { Logo } from "../micro/marks";
import { Button } from "../ui/button";
import { Terrain } from "./terrain";

const LINKS = [
  ["#process", "How it works"],
  ["#evidence", "Evidence"],
  ["#graph", "Graph"],
  ["#score", "Score"],
  ["#install", "Install"],
];

export function Header() {
  return (
    <header className="sticky top-0 z-40 border-b bg-ground/90 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-[88rem] items-center justify-between gap-6 px-5 sm:px-10">
        <Link href="/" className="flex items-center gap-2.5">
          <Logo className="glow size-7" />
          <span className="wide text-sm font-medium">Sentinel</span>
        </Link>
        <nav aria-label="Sections" className="hidden gap-7 text-xs lg:flex">
          {LINKS.map(([href, text]) => (
            <a key={href} href={href} className="text-muted transition-colors hover:text-ink">
              {text}
            </a>
          ))}
        </nav>
        <div className="flex gap-2">
          <Button asChild variant="quiet" className="hidden sm:inline-flex">
            <a href={REPOSITORY_URL}>GitHub</a>
          </Button>
          <Button asChild>
            <Link href="/login">Sign in</Link>
          </Button>
        </div>
      </div>
    </header>
  );
}

export function Closing() {
  return (
    <section className="relative isolate overflow-hidden border-t">
      <Terrain />
      <div className="mx-auto flex min-h-[34rem] max-w-[88rem] flex-col justify-end px-5 py-16 sm:px-10">
        <h2 className="wide max-w-4xl text-3xl font-medium leading-tight sm:text-5xl">Your code, your server, your call.</h2>
        <p className="mt-5 max-w-xl text-sm">
          Sentinel is Apache 2.0 and runs wherever Docker does. Read the rules, change the limits, write your own.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Button asChild variant="primary" size="lg">
            <Link href="/register">Audit a repository</Link>
          </Button>
          <Button asChild size="lg" className="bg-ground">
            <a href={REPOSITORY_URL}>Read the source</a>
          </Button>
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
    <footer className="border-t">
      <div className="mx-auto flex max-w-[88rem] flex-wrap justify-between gap-x-10 gap-y-5 px-5 py-8 text-xs text-muted sm:px-10">
        <p>
          Numbers on this page: Sentinel {selfScan.engine_version} on its own code, commit{" "}
          <a href={`${REPOSITORY_URL}/commit/${selfScan.commit}`} className="text-ink underline underline-offset-4">
            {shortCommit(selfScan.commit)}
          </a>
        </p>
        <ul className="flex flex-wrap gap-x-6 gap-y-2">
          {links.map(([href, text]) => (
            <li key={href}>
              <a href={href} className="hover:text-ink">
                {text}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </footer>
  );
}
