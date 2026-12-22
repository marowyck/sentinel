import type { Metadata } from "next";
import { HistoryPage } from "@/components/app/history";

export const metadata: Metadata = { title: "Analysis history" };

export default function Page() {
  return <HistoryPage />;
}
