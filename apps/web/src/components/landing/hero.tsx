import Link from "next/link";
import { REPOSITORY_URL, selfScan } from "@/lib/self-scan";
import { shortCommit } from "@/lib/utils";
import { Particles } from "../micro/particles";
import { Button } from "../ui/button";
import { Instrument } from "./instrument";
import { Reveal } from "./reveal";

const { rules, commit } = selfScan;

export function Hero() {
  return (
    <section className="sheet pb-10">
      <div className="relative flex flex-col border lg:min-h-[calc(100dvh-5.5rem)]">
        <div aria-hidden className="absolute inset-y-0 left-1/2 border-l" />
        <div aria-hidden className="absolute inset-y-0 left-3/4 hidden border-l lg:block" />
        <div className="tag relative flex justify-between gap-4 px-5 py-4 text-muted lg:grid lg:grid-cols-4 lg:px-7">
          <span className="lg:col-span-2">Commit {shortCommit(commit)}</span>
          <span className="hidden text-right lg:block lg:pr-7">TypeScript / JavaScript / Python</span>
          <span className="text-right">Source → proof → score</span>
        </div>

        <div className="relative grid flex-1 gap-y-8 px-5 lg:grid-cols-[1fr_21rem_1fr] lg:px-7">
          <div className="flex flex-col justify-end pt-6 lg:pb-9">
            <p className="tag">Static analysis with receipts</p>
            <p className="display mt-3 text-[clamp(3rem,15vw,4.5rem)] leading-[0.9] lg:text-[clamp(3.4rem,5.4vw,5.6rem)]">Sentinel</p>
            <Ruler />
          </div>
          <Instrument className="relative z-10 mx-auto w-full max-w-[21rem] self-end lg:-mb-32" />
          <div className="hidden flex-col justify-end pb-9 lg:ml-[calc(50%-2.6rem)] lg:flex">
            <Particles className="h-48 w-full" />
            <p className="mt-6 leading-relaxed">
              Finds what is fragile or unsafe in a repository, and tells you which results are measured, which are inferred and which are an opinion.
            </p>
          </div>
        </div>

        <div className="signal relative mt-8 flex h-14 items-center gap-6 overflow-hidden lg:mt-0">
          <p className="tag z-10 flex h-full shrink-0 items-center gap-3 bg-phosphor pl-5 pr-4 lg:pl-7">
            <span className="text-xl tracking-tight">{String(rules.length).padStart(3, "0")}</span> Rules
          </p>
          <Ticker />
        </div>

        <div className="relative px-5 pb-8 pt-6 lg:px-7">
          <p className="mb-6 leading-relaxed lg:hidden">
            Finds what is fragile or unsafe in a repository, and tells you which results are measured, which are inferred and which are an opinion.
          </p>
          <p className="tag hidden lg:block">It never runs your code</p>
          <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-8 lg:mt-16">
            <h1 className="display text-[clamp(2.1rem,10.4vw,4rem)] lg:text-[clamp(3.6rem,6vw,6.4rem)]">
              <Reveal text="Audit the code." /> <br />
              <Reveal text="See the proof." />
            </h1>
            <div className="flex flex-wrap gap-3 bg-ground">
              <Button asChild variant="primary" size="lg">
                <Link href="/register">Audit a repository</Link>
              </Button>
              <Button asChild size="lg">
                <a href={REPOSITORY_URL}>View source</a>
              </Button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/** Every rule in the catalogue, running past behind the instrument. */
function Ticker() {
  const text = rules.map((rule) => `${rule.id} ${rule.name}`).join("     ");
  return (
    <div aria-hidden className="marquee flex whitespace-pre text-xs">
      <span>{text}     </span>
      <span>{text}     </span>
    </div>
  );
}

function Ruler() {
  return (
    <svg aria-hidden viewBox="0 0 101 9" className="mt-5 h-2.5 w-28" stroke="currentColor">
      {Array.from({ length: 21 }, (_, i) => (
        <path key={i} d={`M${i * 5 + 0.5} 9V${i % 5 ? 5 : 0}`} />
      ))}
    </svg>
  );
}
