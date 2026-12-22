import Link from "next/link";
import { REPOSITORY_URL, selfScan, totalFindings } from "@/lib/self-scan";
import { formatNumber, shortCommit } from "@/lib/utils";
import { Frame } from "../micro/frame";
import { Globe } from "../micro/globe";
import { Button } from "../ui/button";
import { Reveal } from "./reveal";
import { Sight } from "./sight";

const { graph, worst, summary } = selfScan;
const index = new Map(graph.nodes.map((node, i) => [node.id, i]));
const nodes = graph.nodes.map(({ id }) => ({ id, severity: worst[id] ?? null }));
const edges = graph.edges.map((e): [number, number] => [index.get(e.source)!, index.get(e.target)!]);

export function Hero() {
  return (
    <section className="overflow-hidden">
      <div className="mx-auto grid max-w-[88rem] items-center gap-x-12 gap-y-14 px-5 pb-20 pt-12 sm:px-10 lg:min-h-[calc(100dvh-4rem)] lg:grid-cols-[1.05fr_1fr] lg:py-14">
        <div>
          <h1 className="wide text-[2.1rem] font-medium leading-[1.12] sm:text-5xl xl:text-[3.6rem]">
            <Reveal text="Audit the code." /> <br />
            <Reveal text="See the proof." />
          </h1>
          <p className="mt-7 max-w-lg text-sm leading-relaxed text-muted sm:text-base sm:leading-relaxed">
            Sentinel reads TypeScript, JavaScript and Python, finds what is fragile or unsafe, and tells you which results are measured, which are inferred and which are an opinion.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <Button asChild variant="primary" size="lg">
              <Link href="/register">Audit a repository</Link>
            </Button>
            <Button asChild size="lg">
              <a href={REPOSITORY_URL}>View source</a>
            </Button>
          </div>
        </div>
        <figure className="mx-auto w-full max-w-[40rem] py-5 sm:px-7">
          <Frame className="aspect-square">
            <Sight />
            <Globe
              nodes={nodes}
              edges={edges}
              className="size-full"
              label={`Wireframe sphere with the ${nodes.length} source files of Sentinel and the ${edges.length} imports between them`}
            />
          </Frame>
          <figcaption className="narrow mt-8 text-xs text-muted">
            This is Sentinel, read by Sentinel at commit {shortCommit(selfScan.commit)}. Each point is one of {formatNumber(nodes.length)} files, each arc one of{" "}
            {formatNumber(edges.length)} imports. {formatNumber(totalFindings)} findings in {formatNumber(summary.loc)} lines.
          </figcaption>
        </figure>
      </div>
    </section>
  );
}
