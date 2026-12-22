import Link from "next/link";
import type { Finding } from "@/lib/types";
import { OriginMark, SeverityMark, StatusText } from "../ui/marks";
import { Table, Td, Th } from "../ui/table";

export function FindingsTable({
  findings,
  selected,
  onSelect,
}: {
  findings: Finding[];
  selected?: Set<string>;
  onSelect?: (ids: string[], checked: boolean) => void;
}) {
  const all = selected && findings.length > 0 && findings.every((f) => selected.has(f.id));
  return (
    <Table label="Findings">
      <thead>
        <tr>
          {onSelect && (
            <Th className="w-8 pr-0">
              <input
                type="checkbox"
                aria-label="Select all on this page"
                className="accent-ink"
                checked={all}
                onChange={(e) => onSelect(findings.map((f) => f.id), e.target.checked)}
              />
            </Th>
          )}
          <Th>Severity</Th>
          <Th>Finding</Th>
          <Th>Origin</Th>
          <Th>Rule</Th>
          <Th>Status</Th>
        </tr>
      </thead>
      <tbody>
        {findings.map((finding) => (
          <tr key={finding.id} className="hover:bg-raised">
            {onSelect && (
              <Td className="pr-0">
                <input
                  type="checkbox"
                  aria-label={`Select ${finding.title} in ${finding.path}`}
                  className="accent-ink"
                  checked={selected?.has(finding.id) ?? false}
                  onChange={(e) => onSelect([finding.id], e.target.checked)}
                />
              </Td>
            )}
            <Td>
              <SeverityMark severity={finding.severity} />
            </Td>
            <Td className="min-w-72">
              <Link href={`/findings/${finding.id}`} className="font-medium underline-offset-4 hover:underline">
                {finding.title}
                {finding.symbol && <span className="font-normal text-muted"> {finding.symbol.replaceAll("|", ", ")}</span>}
              </Link>
              <p className="break-all text-muted">{location(finding)}</p>
            </Td>
            <Td>
              <OriginMark origin={finding.origin} />
            </Td>
            <Td className="whitespace-nowrap">{finding.rule_id}</Td>
            <Td>
              <StatusText status={finding.status} />
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}

export function location(finding: Pick<Finding, "path" | "start_line" | "end_line">): string {
  if (!finding.path) return "Whole repository";
  if (!finding.start_line) return finding.path;
  const end = finding.end_line > finding.start_line ? `-${finding.end_line}` : "";
  return `${finding.path}:${finding.start_line}${end}`;
}
