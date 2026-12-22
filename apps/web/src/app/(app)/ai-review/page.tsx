import type { Metadata } from "next";
import { AiReviewPage } from "@/components/app/ai-review";

export const metadata: Metadata = { title: "AI review" };

export default function Page() {
  return <AiReviewPage />;
}
