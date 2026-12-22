import type { Metadata } from "next";
import { FindingPage } from "@/components/app/finding-page";

export const metadata: Metadata = { title: "Finding" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  return <FindingPage id={(await params).id} />;
}
