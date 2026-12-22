import type { Metadata } from "next";
import { ArchitecturePage } from "@/components/app/architecture";

export const metadata: Metadata = { title: "Architecture" };

export default function Page() {
  return <ArchitecturePage />;
}
