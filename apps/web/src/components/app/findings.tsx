"use client";

import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, query, refresh, useApi } from "@/lib/api";
import { CATEGORIES, type FindingPage, ORIGINS, SEVERITIES, STATUSES } from "@/lib/types";
import { formatNumber, label, plural } from "@/lib/utils";
import { Button } from "../ui/button";
import { Input, Select } from "../ui/field";
import { SeverityCounts, SeverityMark } from "../ui/marks";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { FindingsTable } from "./findings-table";
import { useRepository, WithAnalysis } from "./repository";
import { StatusDialog } from "./status-dialog";

const FILTERS = [
  { name: "severity", options: SEVERITIES },
  { name: "status", options: STATUSES },
  { name: "category", options: CATEGORIES },
  { name: "origin", options: ORIGINS },
] as const;
const GROUPS = ["rule", "file", "category", "severity"] as const;
const SORTS = { severity: "Severity", path: "File", rule: "Rule", created: "Newest" };
/** Where a click on a group leads: the filter that shows only that group. */
const GROUP_FILTER = { rule: "rule", file: "path", category: "category", severity: "severity" } as const;
const PAGE_SIZE = 50;

export function FindingsPage() {
  return <WithAnalysis>{() => <Findings />}</WithAnalysis>;
}

function Findings() {
  const { repository } = useRepository();
  const params = useSearchParams();
  const router = useRouter();
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState(false);
  const read = (name: string) => params.get(name) ?? "";
  // Open work first. "all" is explicit, so the address always says what is shown.
  const status = read("status") || "open";
  const page = Math.max(1, Number(read("page")) || 1);

  const search = query({
    repository_id: repository?.id,
    severity: read("severity"),
    status: status === "all" ? "" : status,
    category: read("category"),
    origin: read("origin"),
    rule: read("rule"),
    path: read("path"),
    q: read("q"),
    sort: read("sort"),
    group: read("group"),
    page,
    size: PAGE_SIZE,
  });
  const { data, error, mutate } = useApi<FindingPage>(`/findings${search}`, { keepPreviousData: true });

  function change(values: Record<string, string>) {
    const next = new URLSearchParams(params);
    if (repository) next.set("repo", repository.id);
    next.delete("page");
    for (const [key, value] of Object.entries(values)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setSelected(new Set());
    router.replace(`/findings?${next}`, { scroll: false });
  }

  function select(ids: string[], checked: boolean) {
    const next = new Set(selected);
    ids.forEach((id) => (checked ? next.add(id) : next.delete(id)));
    setSelected(next);
  }

  const pages = Math.max(1, Math.ceil((data?.total ?? 0) / PAGE_SIZE));
  const group = read("group") as (typeof GROUPS)[number] | "";
  const filtered = ["severity", "category", "origin", "rule", "path", "q", "status"].some(read);

  return (
    <div>
      <PageHeader title="Findings" description={repository?.name}>
        {selected.size > 0 && (
          <Button variant="primary" onClick={() => setEditing(true)}>
            Change status of {formatNumber(selected.size)}
          </Button>
        )}
      </PageHeader>
      <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-7">
        <Input
          key={read("q")}
          type="search"
          aria-label="Search findings"
          placeholder="Search, then Enter"
          defaultValue={read("q")}
          className="col-span-2 xl:col-span-1"
          onKeyDown={(e) => e.key === "Enter" && change({ q: e.currentTarget.value.trim() })}
          onBlur={(e) => e.currentTarget.value.trim() !== read("q") && change({ q: e.currentTarget.value.trim() })}
        />
        {FILTERS.map(({ name, options }) => (
          <Select
            key={name}
            aria-label={label(name)}
            value={name === "status" ? status : read(name)}
            onChange={(e) => change({ [name]: e.target.value })}
          >
            <option value={name === "status" ? "all" : ""}>Any {name}</option>
            {options.map((option) => (
              <option key={option} value={option}>
                {label(option)}
              </option>
            ))}
          </Select>
        ))}
        <Select aria-label="Group by" value={group} onChange={(e) => change({ group: e.target.value })}>
          <option value="">No grouping</option>
          {GROUPS.map((name) => (
            <option key={name} value={name}>
              By {name}
            </option>
          ))}
        </Select>
        <Select aria-label="Sort by" value={read("sort") || "severity"} onChange={(e) => change({ sort: e.target.value })}>
          {Object.entries(SORTS).map(([value, text]) => (
            <option key={value} value={value}>
              Sort: {text}
            </option>
          ))}
        </Select>
      </div>
      {(["rule", "path"] as const).some(read) && (
        <div className="mb-4 flex flex-wrap gap-2">
          {(["rule", "path"] as const).filter(read).map((name) => (
            <Button key={name} size="sm" onClick={() => change({ [name]: "" })} aria-label={`Remove filter ${name} ${read(name)}`}>
              {read(name)} <X />
            </Button>
          ))}
        </div>
      )}
      {error ? (
        <Failure message={error.message} onRetry={() => mutate()} />
      ) : !data ? (
        <Loading rows={10} />
      ) : (
        <Panel
          title={plural(data.total, "finding")}
          aside={<SeverityCounts counts={data.severity} />}
          flush
        >
          {data.total === 0 ? (
            <Empty title={filtered ? "No findings match these filters" : "No open findings"}>
              {filtered ? (
                <Button size="sm" onClick={() => router.replace(`/findings?repo=${repository?.id}`)}>
                  Clear filters
                </Button>
              ) : (
                <p>Findings that were resolved or dismissed are still available through the status filter.</p>
              )}
            </Empty>
          ) : group ? (
            <ul className="divide-y">
              {data.groups.map((item) => (
                <li key={item.key}>
                  <button
                    type="button"
                    onClick={() => change({ [GROUP_FILTER[group]]: item.key, group: "" })}
                    className="narrow grid w-full grid-cols-[7rem_minmax(0,1fr)_auto] items-center gap-4 px-4 py-3 text-left text-xs hover:bg-raised"
                  >
                    <SeverityMark severity={item.worst} />
                    <span className="min-w-0 break-words">
                      {group === "category" || group === "severity" ? label(item.label) : item.label || "Whole repository"}
                      {group === "rule" && <span className="text-muted"> {item.key}</span>}
                    </span>
                    <span className="figures">{formatNumber(item.count)}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <>
              <FindingsTable findings={data.items} selected={selected} onSelect={select} />
              {pages > 1 && (
                <nav aria-label="Pages" className="flex items-center justify-between border-t px-4 py-2 text-xs">
                  <span className="figures text-muted">
                    Page {page} of {pages}
                  </span>
                  <span className="flex gap-1">
                    <Button variant="quiet" size="icon" aria-label="Previous page" disabled={page <= 1} onClick={() => change({ page: String(page - 1) })}>
                      <ChevronLeft />
                    </Button>
                    <Button variant="quiet" size="icon" aria-label="Next page" disabled={page >= pages} onClick={() => change({ page: String(page + 1) })}>
                      <ChevronRight />
                    </Button>
                  </span>
                </nav>
              )}
            </>
          )}
        </Panel>
      )}
      {editing && (
        <StatusDialog
          open
          onOpenChange={setEditing}
          title={`Change status of ${plural(selected.size, "finding")}`}
          onSubmit={async (value, note) => {
            const { changed } = await api.post<{ changed: number }>("/findings/bulk", { ids: [...selected].slice(0, 200), status: value, note });
            setSelected(new Set());
            await refresh("/findings", "/repositories", "/overview");
            toast.success(`${plural(changed, "finding")} changed to ${label(value).toLowerCase()}`);
          }}
        />
      )}
    </div>
  );
}
