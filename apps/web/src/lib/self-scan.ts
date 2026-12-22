/** Sentinel's analysis of its own repository, saved by scripts/self-scan.sh. */

import data from "@/data/self-scan.json";
import type { Graph, Origin, RuleSpec, Score, Severity, Summary, ToolRun } from "./types";

export interface Example {
  rule_id: string;
  title: string;
  severity: Severity;
  origin: Origin;
  path: string;
  start_line: number;
  end_line: number;
  message: string;
  recommendation: string;
  symbol: string;
  lines: string[];
}

interface SelfScan {
  commit: string;
  date: string;
  engine_version: string;
  score: Score;
  summary: Summary;
  severity: Record<Severity, number>;
  origin: Record<"deterministic" | "heuristic", number>;
  tools: ToolRun[];
  graph: Graph;
  worst: Record<string, Severity>;
  examples: Example[];
  rules: Pick<RuleSpec, "id" | "name" | "category" | "severity" | "origin">[];
  thresholds: Record<string, number>;
  score_method: {
    weights: Record<string, number>;
    severity_points: Record<Severity, number>;
    half_points: Record<string, number>;
    heuristic_factor: number;
  };
}

export const selfScan = data as unknown as SelfScan;
export const REPOSITORY_URL = "https://github.com/marowyck/sentinel";
export const totalFindings = Object.values(selfScan.severity).reduce((a, b) => a + b, 0);
