"use client";

import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, query, refresh, useApi } from "@/lib/api";
import { CATEGORIES, type FindingPage, ORIGINS, type Repository, SEVERITIES, type Status, STATUSES } from "@/lib/types";
import { formatNumber, label, plural } from "@/lib/utils";
import { Button } from "../ui/button";
import { Input, Select } from "../ui/field";
import { SeverityCounts, SeverityMark } from "../ui/marks";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { FindingsTable } from "./findings-table";
import { WithAnalysis } from "./repository";
import { StatusDialog } from "./status-dialog";

const FILTERS = [
  { name: "severity", options: SEVERITIES },
  { name: "status", options: STATUSES },
  { name: "category", options: CATEGORIES },
  { name: "origin", options: ORIGINS },
] as const;
const GROUPS = ["rule", "file", "category", "severity"] as const;
type Group = (typeof GROUPS)[number];
const SORTS = { severity: "Severity", path: "File", rule: "Rule", created: "Newest" };
/** Where a click on a group leads: the filter that shows only that group. */
const GROUP_FILTER = { rule: "rule", file: "path", category: "category", severity: "severity" } as const;
const PAGE_SIZE = 50;

type Change = (values: Record<string, string>) => void;

export function FindingsPage() {
  return <WithAnalysis>{(repository) => <Findings key={repository.id} repository={repository} />}</WithAnalysis>;
}

/** Filters live in the address, so a view can be shared and the back button works. */
function useFilters(repository: Repository) {
  const params = useSearchParams();
  const router = useRouter();
  const read = (name: string) => params.get(name) ?? "";
  // Open work first. "all" is explicit, so the address always says what is shown.
  const status = read("status") || "open";
  const page = Math.max(1, Number(read("page")) || 1);
  const shared = Object.fromEntries(["severity", "category", "origin", "rule", "path", "q", "sort", "group"].map((n) => [n, read(n)]));
  const search = query({ ...shared, repository_id: repository.id, status: status === "all" ? "" : status, page, size: PAGE_SIZE });

  function change(values: Record<string, string>) {
    const next = new URLSearchParams(params);
    next.set("repo", repository.id);
    next.delete("page");
    for (const [key, value] of Object.entries(values)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    router.replace(`/findings?${next}`, { scroll: false });
  }

  const active = ["severity", "category", "origin", "rule", "path", "q", "status"].some(read);
  return { read, status, page, search, change, active, clear: () => router.replace(`/findings?repo=${repository.id}`) };
}

function Findings({ repository }: { repository: Repository }) {
  const filters = useFilters(repository);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState(false);
  const { data, error, mutate } = useApi<FindingPage>(`/findings${filters.search}`, { keepPreviousData: true });

  const change: Change = (values) => {
    setSelected(new Set());
    filters.change(values);
  };

  function select(ids: string[], checked: boolean) {
    const next = new Set(selected);
    ids.forEach((id) => (checked ? next.add(id) : next.delete(id)));
    setSelected(next);
  }

  async function save(status: Status, note: string) {
    const { changed } = await api.post<{ changed: number }>("/findings/bulk", { ids: [...selected], status, note });
    setSelected(new Set());
    await refresh("/findings", "/repositories", "/overview");
    toast.success(`${plural(changed, "finding")} changed to ${label(status).toLowerCase()}`);
  }

  return (
    <div>
      <PageHeader title="Findings" description={repository.name}>
        {selected.size > 0 && (
          <Button variant="primary" onClick={() => setEditing(true)}>
            Change status of {formatNumber(selected.size)}
          </Button>
        )}
      </PageHeader>
      <FilterBar read={filters.read} status={filters.status} onChange={change} />
      {error ? (
        <Failure message={error.message} onRetry={() => mutate()} />
      ) : !data ? (
        <Loading rows={10} />
      ) : (
        <Panel title={plural(data.total, "finding")} aside={<SeverityCounts counts={data.severity} />} flush>
          {data.total === 0 ? (
            <NoFindings filtered={filters.active} onClear={filters.clear} />
          ) : filters.read("group") ? (
            <Groups groups={data.groups} by={filters.read("group") as Group} onChange={change} />
          ) : (
            <>
              <FindingsTable findings={data.items} selected={selected} onSelect={select} />
              <Pager page={filters.page} total={data.total} onChange={change} />
            </>
          )}
        </Panel>
      )}
      {editing && (
        <StatusDialog open onOpenChange={setEditing} title={`Change status of ${plural(selected.size, "finding")}`} onSubmit={save} />
      )}
    </div>
  );
}

function FilterBar({ read, status, onChange }: { read: (name: string) => string; status: string; onChange: Change }) {
  const search = (event: React.SyntheticEvent<HTMLInputElement>) => {
    const text = event.currentTarget.value.trim();
    if (text !== read("q")) onChange({ q: text });
  };
  return (
    <>
      <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4 2xl:grid-cols-8">
        <Input
          key={read("q")}
          type="search"
          aria-label="Search findings"
          placeholder="Search, then Enter"
          defaultValue={read("q")}
          className="col-span-2"
          onKeyDown={(e) => e.key === "Enter" && search(e)}
          onBlur={search}
        />
        {FILTERS.map(({ name, options }) => (
          <Select key={name} aria-label={label(name)} value={name === "status" ? status : read(name)} onChange={(e) => onChange({ [name]: e.target.value })}>
            <option value={name === "status" ? "all" : ""}>Any {name}</option>
            {options.map((option) => (
              <option key={option} value={option}>
                {label(option)}
              </option>
            ))}
          </Select>
        ))}
        <Select aria-label="Group by" value={read("group")} onChange={(e) => onChange({ group: e.target.value })}>
          <option value="">No grouping</option>
          {GROUPS.map((name) => (
            <option key={name} value={name}>
              By {name}
            </option>
          ))}
        </Select>
        <Select aria-label="Sort by" value={read("sort") || "severity"} onChange={(e) => onChange({ sort: e.target.value })}>
          {Object.entries(SORTS).map(([value, text]) => (
            <option key={value} value={value}>
              By {text.toLowerCase()}
            </option>
          ))}
        </Select>
      </div>
      <div className="mb-4 flex flex-wrap gap-2 empty:hidden">
        {["rule", "path"].filter(read).map((name) => (
          <Button key={name} size="sm" onClick={() => onChange({ [name]: "" })} aria-label={`Remove filter ${name} ${read(name)}`}>
            {read(name)} <X />
          </Button>
        ))}
      </div>
    </>
  );
}

function NoFindings({ filtered, onClear }: { filtered: boolean; onClear: () => void }) {
  return filtered ? (
    <Empty title="No findings match these filters">
      <Button size="sm" onClick={onClear}>
        Clear filters
      </Button>
    </Empty>
  ) : (
    <Empty title="No open findings">
      <p>Findings that were resolved or dismissed are still available through the status filter.</p>
    </Empty>
  );
}

function Groups({ groups, by, onChange }: { groups: FindingPage["groups"]; by: Group; onChange: Change }) {
  const named = by === "category" || by === "severity";
  return (
    <ul className="divide-y">
      {groups.map((item) => (
        <li key={item.key}>
          <button
            type="button"
            onClick={() => onChange({ [GROUP_FILTER[by]]: item.key, group: "" })}
            className="narrow grid w-full grid-cols-[7rem_minmax(0,1fr)_auto] items-center gap-4 px-4 py-3 text-left text-xs hover:bg-raised"
          >
            <SeverityMark severity={item.worst} />
            <span className="min-w-0 break-words">
              {named ? label(item.label) : item.label || "Whole repository"}
              {by === "rule" && <span className="text-muted"> {item.key}</span>}
            </span>
            <span className="figures">{formatNumber(item.count)}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Pager({ page, total, onChange }: { page: number; total: number; onChange: Change }) {
  const pages = Math.ceil(total / PAGE_SIZE);
  if (pages <= 1) return null;
  const go = (target: number) => onChange({ page: String(target) });
  return (
    <nav aria-label="Pages" className="flex items-center justify-between border-t px-4 py-2 text-xs">
      <span className="figures text-muted">
        Page {page} of {pages}
      </span>
      <span className="flex gap-1">
        <Button variant="quiet" size="icon" aria-label="Previous page" disabled={page <= 1} onClick={() => go(page - 1)}>
          <ChevronLeft />
        </Button>
        <Button variant="quiet" size="icon" aria-label="Next page" disabled={page >= pages} onClick={() => go(page + 1)}>
          <ChevronRight />
        </Button>
      </span>
    </nav>
  );
}
