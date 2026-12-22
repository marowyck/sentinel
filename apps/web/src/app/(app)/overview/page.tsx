import type { Metadata } from "next";
import { OverviewPage } from "@/components/app/overview";

export const metadata: Metadata = { title: "Overview" };

export default function Page() {
  return <OverviewPage />;
}
