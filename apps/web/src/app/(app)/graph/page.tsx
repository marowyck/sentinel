import type { Metadata } from "next";
import { GraphPage } from "@/components/app/graph";

export const metadata: Metadata = { title: "Dependency graph" };

export default function Page() {
  return <GraphPage />;
}
