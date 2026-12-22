import { Evidence } from "@/components/landing/evidence";
import { Examples } from "@/components/landing/examples";
import { Closing, Footer, Header } from "@/components/landing/frame";
import { GraphSection } from "@/components/landing/graph-section";
import { Hero } from "@/components/landing/hero";
import { Install } from "@/components/landing/install";
import { Isolation } from "@/components/landing/isolation";
import { Process } from "@/components/landing/process";
import { ScoreSection } from "@/components/landing/score-section";

export default function LandingPage() {
  return (
    <>
      <Header />
      <main>
        <Hero />
        <Process />
        <Evidence />
        <Examples />
        <GraphSection />
        <Isolation />
        <ScoreSection />
        <Install />
        <Closing />
      </main>
      <Footer />
    </>
  );
}
