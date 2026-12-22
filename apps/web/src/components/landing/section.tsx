import { cn } from "@/lib/utils";

interface SectionProps {
  id?: string;
  /** Short name in the strip above the section. */
  name: string;
  note?: React.ReactNode;
  className?: string;
  children: React.ReactNode;
}

export function Section({ id, name, note, className, children }: SectionProps) {
  return (
    <section id={id} className="scroll-mt-16 border-t">
      <div className="sheet">
        <div className="tag flex justify-between gap-6 border-b py-4">
          <span>{name}</span>
          {note && <span className="text-right text-muted">{note}</span>}
        </div>
        <div className={cn("py-16 lg:py-24", className)}>{children}</div>
      </div>
    </section>
  );
}

export function Heading({ children, text, className }: { children: React.ReactNode; text?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("grid items-end gap-x-16 gap-y-6 lg:grid-cols-[1.5fr_1fr]", className)}>
      <h2 className="display text-[2rem] sm:text-5xl xl:text-6xl">{children}</h2>
      {text && <p className="max-w-lg text-muted">{text}</p>}
    </div>
  );
}
