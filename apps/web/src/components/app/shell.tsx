"use client";

import {
  Activity,
  Bot,
  Boxes,
  ChartNoAxesColumn,
  FolderGit2,
  GitFork,
  History,
  ListChecks,
  LogOut,
  Menu,
  Settings,
  Shield,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { api, forgetEverything, useUser } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Logo } from "../micro/marks";
import { Button } from "../ui/button";
import { Led } from "../ui/device";
import { Select } from "../ui/field";
import { Failure, Loading } from "../ui/panel";
import { useRepository } from "./repository";

const LINKS = [
  { href: "/overview", text: "Overview", icon: Activity },
  { href: "/repositories", text: "Repositories", icon: FolderGit2 },
  { href: "/history", text: "Analysis history", icon: History, scoped: true },
  { href: "/findings", text: "Findings", icon: ListChecks, scoped: true },
  { href: "/graph", text: "Dependency graph", icon: GitFork, scoped: true },
  { href: "/architecture", text: "Architecture", icon: Boxes, scoped: true },
  { href: "/security", text: "Security", icon: Shield, scoped: true },
  { href: "/metrics", text: "Metrics", icon: ChartNoAxesColumn, scoped: true },
  { href: "/ai-review", text: "AI review", icon: Bot, scoped: true },
  { href: "/settings", text: "Settings", icon: Settings },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const user = useUser();
  const router = useRouter();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const signedOut = user.error?.status === 401;

  useEffect(() => {
    if (signedOut) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [signedOut, router, pathname]);

  if (user.error && !signedOut) {
    return (
      <main className="mx-auto max-w-md px-6 py-24">
        <Failure message={user.error.message} onRetry={() => user.mutate()} />
      </main>
    );
  }
  if (!user.data) return <Loading label="Opening Sentinel" />;

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15.5rem_minmax(0,1fr)]">
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:bg-ink focus:px-3 focus:py-2 focus:text-ground">
        Skip to content
      </a>
      <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b bg-ground px-4 lg:hidden">
        <Brand />
        <Button variant="quiet" size="icon" aria-expanded={open} aria-controls="navigation" aria-label={open ? "Close menu" : "Open menu"} onClick={() => setOpen(!open)}>
          {open ? <X /> : <Menu />}
        </Button>
      </header>
      <aside
        id="navigation"
        className={cn(
          "fixed inset-x-0 bottom-0 top-14 z-40 flex-col overflow-y-auto border-r bg-ground lg:sticky lg:top-0 lg:flex lg:h-dvh",
          open ? "flex" : "hidden",
        )}
      >
        <div className="hidden h-16 items-center px-5 lg:flex">
          <Brand />
        </div>
        <Suspense fallback={<Loading rows={8} />}>
          <Navigation pathname={pathname} onNavigate={() => setOpen(false)} />
        </Suspense>
        <Account name={user.data.name} email={user.data.email} />
      </aside>
      <main id="content" className="min-w-0 px-4 py-6 sm:px-8 sm:py-8">
        <div className="mx-auto max-w-[84rem]">
          <Suspense fallback={<Loading />}>{children}</Suspense>
        </div>
      </main>
    </div>
  );
}

function Brand() {
  return (
    <Link href="/overview" className="flex items-center gap-2.5">
      <Logo className="glow size-7" />
      <span className="tag text-xs">Sentinel</span>
    </Link>
  );
}

function Navigation({ pathname, onNavigate }: { pathname: string; onNavigate: () => void }) {
  const { repositories, repository } = useRepository();
  const router = useRouter();
  const scoped = LINKS.some((l) => l.scoped && pathname.startsWith(l.href));

  function choose(id: string) {
    onNavigate();
    router.push(scoped ? `${pathname}?repo=${id}` : `/repositories/${id}`);
  }

  return (
    <nav aria-label="Main" className="flex-1 px-3 py-2">
      {repositories && repositories.length > 0 && (
        <div className="mb-4 px-2">
          <label htmlFor="repository" className="tag mb-2 block text-muted">
            Repository
          </label>
          <Select id="repository" value={repository?.id ?? ""} onChange={(e) => choose(e.target.value)} className="narrow">
            {repositories.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </Select>
        </div>
      )}
      <ul className="space-y-1">
        {LINKS.map(({ href, text, icon: Icon, scoped: needsRepository }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <li key={href}>
              <Link
                href={needsRepository && repository ? `${href}?repo=${repository.id}` : href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                data-on={active || undefined}
                className={cn(
                  "tag flex h-10 items-center gap-3 rounded-md px-3",
                  active ? "key" : "border border-transparent text-muted hover:text-ink",
                )}
              >
                <Icon className="size-3.5" aria-hidden />
                {text}
                {active && <Led on className="ml-auto" />}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function Account({ name, email }: { name: string; email: string }) {
  const router = useRouter();

  async function signOut() {
    await api.post("/auth/logout").catch(() => undefined); // an expired session is already signed out
    router.replace("/login");
    await forgetEverything();
  }

  return (
    <div className="flex items-center justify-between gap-2 border-t px-5 py-3">
      <div className="min-w-0">
        <p className="truncate text-xs">{name}</p>
        <p className="narrow truncate text-[11px] text-muted">{email}</p>
      </div>
      <Button variant="quiet" size="icon" aria-label="Sign out" title="Sign out" onClick={signOut}>
        <LogOut />
      </Button>
    </div>
  );
}
