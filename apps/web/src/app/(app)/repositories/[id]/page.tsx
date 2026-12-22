import type { Metadata } from "next";
import { RepositoryPage } from "@/components/app/repository-page";

export const metadata: Metadata = { title: "Repository" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  return <RepositoryPage id={(await params).id} />;
}
