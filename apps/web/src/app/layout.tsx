import type { Metadata } from "next";
import { Doto, Martian_Mono } from "next/font/google";
import { Toaster } from "sonner";
import "./globals.css";

const martian = Martian_Mono({ subsets: ["latin"], variable: "--font-martian", axes: ["wdth"] });
const doto = Doto({ subsets: ["latin"], variable: "--font-doto", weight: ["800"] });

export const metadata: Metadata = {
  title: { default: "Sentinel: codebase auditor", template: "%s | Sentinel" },
  description:
    "Open source static analysis for TypeScript, JavaScript and Python. Finds structural, dependency and security problems, and says how sure it is about each one.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${martian.variable} ${doto.variable}`}>
      <body>
        {children}
        <Toaster
          theme="dark"
          position="bottom-right"
          toastOptions={{ style: { background: "#272a27", border: "1px solid #5d655d", color: "#e4eee2", borderRadius: 3, fontFamily: "var(--font-martian)" } }}
        />
      </body>
    </html>
  );
}
