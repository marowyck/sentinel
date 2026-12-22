import { cn } from "@/lib/utils";

export function Section({ id, className, children }: { id?: string; className?: string; children: React.ReactNode }) {
  return (
    <section id={id} className={cn("scroll-mt-16 border-t", className)}>
      <div className="mx-auto max-w-[88rem] px-5 py-20 sm:px-10 lg:py-28">{children}</div>
    </section>
  );
}

export function Heading({ children, text }: { children: React.ReactNode; text?: React.ReactNode }) {
  return (
    <div className="max-w-3xl">
      <h2 className="wide text-2xl font-medium leading-tight sm:text-4xl">{children}</h2>
      {text && <p className="mt-5 max-w-2xl text-sm text-muted">{text}</p>}
    </div>
  );
}
