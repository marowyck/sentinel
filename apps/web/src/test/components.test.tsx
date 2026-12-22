import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PartialNotice } from "@/components/app/analysis-status";
import { Code } from "@/components/app/code";
import { FindingsTable, location } from "@/components/app/findings-table";
import { StatusDialog } from "@/components/app/status-dialog";
import { SeverityBars } from "@/components/charts/bars";
import { ScoreDial, ScoreTable } from "@/components/charts/score";
import { Trend } from "@/components/charts/trend";
import { ScoreSection } from "@/components/landing/score-section";
import { ConfirmDialog } from "@/components/ui/dialog";
import { OriginMark } from "@/components/ui/marks";
import type { Analysis, Finding } from "@/lib/types";

const finding = {
  id: "1", title: "Deep nesting", symbol: "load", path: "src/a.ts", start_line: 3, end_line: 9,
  severity: "medium", origin: "heuristic", rule_id: "SNT-SM003", status: "open",
} as Finding;

describe("status dialog", () => {
  it("asks for a reason before a finding is dismissed", async () => {
    const save = vi.fn(async () => undefined);
    const close = vi.fn();
    render(<StatusDialog open onOpenChange={close} current="open" title="Change status" onSubmit={save} />);
    expect(screen.queryByRole("option", { name: "Open" })).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Status"), "ignored");
    expect(screen.getByLabelText("Reason")).toBeRequired();
    await userEvent.type(screen.getByLabelText("Reason"), "Generated code");
    await userEvent.click(screen.getByRole("button", { name: "Save status" }));
    expect(save).toHaveBeenCalledWith("ignored", "Generated code");
    expect(close).toHaveBeenCalledWith(false);
  });

  it("stays open and shows why saving failed", async () => {
    const close = vi.fn();
    render(<StatusDialog open onOpenChange={close} current="open" title="Change status" onSubmit={async () => Promise.reject(new Error("Session expired"))} />);
    await userEvent.click(screen.getByRole("button", { name: "Save status" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Session expired");
    expect(close).not.toHaveBeenCalled();
  });
});

it("confirms before deleting", async () => {
  const remove = vi.fn(async () => undefined);
  const change = vi.fn();
  render(<ConfirmDialog open onOpenChange={change} title="Delete?" description="For good." action="Delete" onConfirm={remove} />);
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(remove).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(remove).toHaveBeenCalledOnce();
});

describe("findings table", () => {
  it("links to the finding, labels its origin and selects it", async () => {
    const select = vi.fn();
    render(<FindingsTable findings={[finding]} selected={new Set()} onSelect={select} />);
    expect(screen.getByRole("link", { name: /Deep nesting/ })).toHaveAttribute("href", "/findings/1");
    expect(screen.getByText("Heuristic")).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("Select Deep nesting in src/a.ts"));
    expect(select).toHaveBeenCalledWith(["1"], true);
  });

  it("describes where a finding is", () => {
    expect(location(finding)).toBe("src/a.ts:3-9");
    expect(location({ path: "a", start_line: 2, end_line: 2 })).toBe("a:2");
    expect(location({ path: "", start_line: 0, end_line: 0 })).toBe("Whole repository");
  });
});

it("never hides that a scanner did not run", () => {
  const analysis = { partial: true, limitations: [], tools: [{ tool: "semgrep", status: "failed", reason: "timed out", version: "", findings: 0 }] } as unknown as Analysis;
  render(<PartialNotice analysis={analysis} />);
  expect(screen.getByText("semgrep did not run: timed out")).toBeInTheDocument();
});

it("shows analysed code as text", () => {
  render(<Code start={4} lines={["<img src=x onerror=alert(1)>", ""]} from={4} to={4} label="Source" />);
  expect(screen.getByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
  expect(document.querySelector("img")).toBeNull();
});

describe("charts", () => {
  it("says a part was not measured instead of showing zero", () => {
    render(<ScoreTable score={{ components: [{ name: "testing", weight: 10, score: null, detail: "no coverage report found" }] }} />);
    expect(screen.getByText("not measured")).toBeInTheDocument();
  });

  it("describes the score to screen readers", () => {
    render(<ScoreDial score={{ value: 72, grade: "C" }} />);
    expect(screen.getByRole("img")).toHaveAccessibleName("Health score 72 of 100, grade C");
  });

  it("lists every severity with its count", () => {
    render(<SeverityBars counts={{ high: 3 }} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(5);
    expect(within(screen.getAllByRole("listitem")[1]).getByText("3")).toBeInTheDocument();
  });

  it("draws a trend only when there is one, with a table and keyboard access", async () => {
    const point = { id: "a", date: "2026-01-01T00:00:00Z", value: 5 };
    const { rerender } = render(<Trend name="Findings" points={[point]} />);
    expect(screen.getByText(/One analysis so far/)).toBeInTheDocument();
    rerender(<Trend name="Findings" points={[point, { ...point, id: "b", value: 9 }]} />);
    expect(screen.getAllByRole("rowheader")).toHaveLength(2);
    screen.getByRole("img").focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getByRole("status")).toHaveTextContent("Findings: 9");
  });
});

it("marks AI text as AI", () => {
  render(<OriginMark origin="ai" />);
  expect(screen.getByText("AI suggestion")).toHaveAttribute("title", "Written by a language model");
});

it("recalculates the score desk, limits it and resets it", async () => {
  render(<ScoreSection />);
  const result = screen.getByRole("status");
  const before = result.textContent;
  fireEvent.change(screen.getByRole("slider", { name: /^Security/ }), { target: { value: "0" } });
  expect(result.textContent).not.toBe(before);
  await userEvent.click(screen.getByRole("button", { name: "Reset" }));
  expect(result.textContent).toBe(before);
  await userEvent.click(screen.getByRole("button", { name: "Critical open" }));
  expect(result).toHaveTextContent("59");
  expect(screen.getByRole("slider", { name: /^Testing/ })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Measure testing" }));
  expect(screen.getByRole("slider", { name: /^Testing/ })).toBeEnabled();
});
