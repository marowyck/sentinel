export const SEVERITIES = ["critical", "high", "medium", "low", "info"] as const;
export type Severity = (typeof SEVERITIES)[number];

export const STATUSES = ["open", "in_progress", "resolved", "ignored", "false_positive"] as const;
export type Status = (typeof STATUSES)[number];

export const ORIGINS = ["deterministic", "heuristic", "ai"] as const;
export type Origin = (typeof ORIGINS)[number];

export const CATEGORIES = [
  "security",
  "complexity",
  "smell",
  "duplication",
  "dependency",
  "architecture",
  "testing",
] as const;
export type Category = (typeof CATEGORIES)[number];

export interface User {
  id: string;
  name: string;
  email: string;
  has_password: boolean;
  github_login: string | null;
  github_private: boolean;
  csrf_token: string;
}

export interface ScoreComponent {
  name: string;
  weight: number;
  score: number | null;
  detail: string;
}

export interface Score {
  value: number | null;
  grade: string | null;
  cap: { limit: number; reason: string } | null;
  components: ScoreComponent[];
}

export interface Summary {
  files: number;
  analysed_files: number;
  source_files: number;
  test_files: number;
  loc: number;
  functions: number;
  classes: number;
  average_cyclomatic: number | null;
  average_cognitive: number | null;
  max_cyclomatic: number;
  duplicated_percent: number;
  coverage_percent: number | null;
  cycles: number;
}

export interface ToolRun {
  tool: string;
  status: "completed" | "unavailable" | "failed" | "skipped";
  version: string;
  reason: string;
  findings: number;
}

export type AnalysisStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface Analysis {
  id: string;
  repository_id: string;
  repository_name?: string;
  status: AnalysisStatus;
  stage: string;
  progress: number;
  error: string | null;
  branch: string | null;
  commit_sha: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  engine_version: string | null;
  partial: boolean;
  cancel_requested: boolean;
  score: Partial<Score>;
  summary: Partial<Summary>;
  counts: {
    total?: number;
    suppressed?: number;
    new?: number;
    severity?: Partial<Record<Severity, number>>;
    category?: Partial<Record<Category, number>>;
    origin?: Partial<Record<Origin, number>>;
  };
  tools: ToolRun[];
  limitations: string[];
  thresholds: Record<string, number>;
}

export interface Repository {
  id: string;
  name: string;
  source: "github" | "upload";
  url: string | null;
  branch: string | null;
  private: boolean;
  thresholds: Record<string, number>;
  exclude: string[];
  created_at: string;
  latest_analysis: Analysis | null;
  active_analysis: Analysis | null;
}

export interface Finding {
  id: string;
  repository_id: string;
  repository_name: string;
  rule_id: string;
  title: string;
  category: Category;
  severity: Severity;
  origin: Origin;
  source: string;
  status: Status;
  path: string;
  start_line: number;
  end_line: number;
  symbol: string;
  message: string;
  recommendation: string;
  evidence: string;
  confidence: number;
  references: string[];
  data: Record<string, unknown>;
  created_at: string;
  last_seen_at: string;
}

export interface FindingEvent {
  id: string;
  kind: string;
  from: Status | null;
  to: Status | null;
  note: string;
  created_at: string;
  actor: string | null;
}

export interface FindingDetail extends Finding {
  source_code: { start: number; lines: string[]; truncated: boolean } | null;
  events: FindingEvent[];
}

export interface FindingPage {
  items: Finding[];
  total: number;
  severity: Partial<Record<Severity, number>>;
  groups: { key: string; label: string; count: number; worst: Severity }[];
  page: number;
  size: number;
}

export interface FunctionMetrics {
  name: string;
  line: number;
  cyclomatic: number;
  cognitive: number;
  nesting: number;
  loc: number;
  parameters: number;
}

export interface FileMetrics {
  path: string;
  language: string;
  test: boolean;
  loc: number;
  comment_lines: number;
  maintainability: number;
  duplicated_lines: number;
  coverage: number | null;
  cyclomatic: number;
  classes: { name: string; line: number; loc: number; methods: number }[];
  functions: FunctionMetrics[];
}

export type EdgeKind = "static" | "type" | "lazy";

export interface GraphNode {
  id: string;
  language: string;
  directory: string;
  loc: number;
  test: boolean;
  fan_in: number;
  fan_out: number;
  instability: number | null;
  centrality: number;
  in_cycle: boolean;
}

export interface GraphEdge {
  source: string;
  target: string;
  kind: EdgeKind;
  line: number;
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  cycles: string[][];
  externals: { name: string; importers: number }[];
}

export interface ArchitectureResult {
  id: string;
  name: string;
  description: string;
  source: string;
  target: string;
  condition: "must_not_import" | "may_only_import";
  severity: Severity;
  status: "passed" | "failed" | "not_applicable";
  files_checked: number;
  violations: number;
}

export interface Architecture {
  rules: ArchitectureResult[];
  layout: { layers: Record<string, number>; features: string[] };
}

export interface ArchitectureRule {
  id: string;
  key: string;
  name: string;
  description: string;
  source: string;
  target: string;
  condition: ArchitectureResult["condition"];
  severity: Severity;
  enabled: boolean;
}

export interface Inventory {
  primary_language: string | null;
  languages: Record<string, number>;
  frameworks: string[];
  build_tools: string[];
  config_files: string[];
  test_files: string[];
  directories: { path: string; files: number }[];
  dependencies: { name: string; version: string; manifest: string; ecosystem: string; dev: boolean }[];
  skipped: { path: string; reason: string }[];
}

export interface RuleSpec {
  id: string;
  name: string;
  category: Category;
  severity: Severity;
  origin: Origin;
  description: string;
  rationale: string;
  recommendation: string;
  references: string[];
  threshold: string | null;
  confidence: number;
}

export interface Catalogue {
  rules: RuleSpec[];
  thresholds: Record<string, number>;
}

export interface DisabledRule {
  rule_id: string;
  reason: string;
  created_at: string;
}

export interface Suggestion {
  title: string;
  path: string;
  start_line: number;
  end_line: number;
  severity: Severity;
  confidence: "high" | "medium" | "low";
  explanation: string;
  suggestion: string;
  finding_id?: string;
}

export interface ReviewOutline {
  path: string | null;
  first_line: number | null;
  last_line: number | null;
  omitted_lines: number;
  estimated_tokens: number;
  includes_source: boolean;
}

export interface Review {
  id: string;
  repository_id: string;
  finding_id: string | null;
  kind: "finding" | "file" | "architecture";
  path: string | null;
  status: "queued" | "running" | "completed" | "failed";
  error: string | null;
  provider: string;
  model: string;
  result: { summary?: string; suggestions?: Suggestion[]; dropped?: number };
  context: ReviewOutline;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number | null;
  created_at: string;
}

export interface AiSettings {
  provider: string | null;
  model: string | null;
  has_key: boolean;
  providers: { id: string; name: string; default_model: string }[];
}

export interface ApiToken {
  id: string;
  name: string;
  prefix: string;
  created_at: string;
  last_used_at: string | null;
}
