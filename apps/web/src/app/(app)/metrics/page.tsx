import type { Metadata } from "next";
import { MetricsPage } from "@/components/app/metrics";

export const metadata: Metadata = { title: "Metrics" };

export default function Page() {
  return <MetricsPage />;
}
