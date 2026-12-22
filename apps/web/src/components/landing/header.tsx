"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Logo } from "../micro/marks";
import { Led } from "../ui/device";

const LINKS = [
  ["process", "Process"],
  ["evidence", "Evidence"],
  ["graph", "Graph"],
  ["score", "Score"],
  ["install", "Install"],
];

/** The section that crosses the middle of the screen. */
function useCurrentSection() {
  const [current, setCurrent] = useState("");
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          if (isIntersecting) setCurrent(target.id);
          else setCurrent((now) => (now === target.id ? "" : now));
        }
      },
      { rootMargin: "-50% 0px -50% 0px" },
    );
    for (const [id] of LINKS) {
      const section = document.getElementById(id);
      if (section) observer.observe(section);
    }
    return () => observer.disconnect();
  }, []);
  return current;
}

export function Header() {
  const current = useCurrentSection();
  return (
    <header className="sticky top-0 z-40 bg-ground/95 backdrop-blur-md">
      <div className="sheet flex h-16 items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-3">
          <Logo className="size-7" />
          <span className="tag text-xs">Sentinel</span>
          <span className="tag hidden text-muted xl:inline">The codebase auditor</span>
        </Link>
        <nav aria-label="Sections" className="body hidden gap-1 rounded-lg p-1 lg:flex">
          {LINKS.map(([id, text]) => (
            <a key={id} href={`#${id}`} aria-current={current === id ? "true" : undefined} data-on={current === id || undefined} className="key tag flex items-center gap-2.5 rounded-md px-3 py-2">
              {text}
              <Led on={current === id} />
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-4 sm:gap-6">
          <Link href="/login" className="tag underline-offset-4 hover:underline">
            Sign in
          </Link>
          <Link href="/register" className="signal tag rounded-full px-4 py-2.5 transition-colors hover:bg-white sm:px-5">
            Audit a repo
          </Link>
        </div>
      </div>
    </header>
  );
}
