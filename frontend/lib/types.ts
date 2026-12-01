export type SessionStatus =
  | "pending"
  | "planning"
  | "researching"
  | "verifying"
  | "analyzing"
  | "writing"
  | "reviewing"
  | "revising"
  | "completed"
  | "failed"
  | "cancelled";

export type AgentStatus = "pending" | "running" | "completed" | "failed" | "requires_review";

export type Depth = "quick" | "standard" | "deep";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at?: string | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Agent {
  id: string;
  name: string;
  role: "planner" | "researcher" | "verifier" | "critic" | "writer" | "qa";
  description: string;
  status: AgentStatus;
  current_task: string | null;
  order_index: number;
  sources_count: number;
  claims_count: number;
  retries: number;
  tokens_used: number;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface ResearchTask {
  id: string;
  title: string;
  objective: string;
  keywords: string[];
  status: "pending" | "running" | "completed" | "failed" | "skipped";
  priority: number;
  iteration: number;
  agent_id: string | null;
  agent_name?: string | null;
  findings_summary: string | null;
  sources_found: number;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface Source {
  id: string;
  index: number | null;
  title: string;
  url: string;
  publisher: string;
  publication_date: string | null;
  retrieval_date: string;
  snippet: string;
  relevance_score: number;
  is_demo: boolean;
  agent_id: string | null;
  agent_name?: string | null;
  task_title?: string | null;
  claim_ids: string[];
  created_at: string | null;
}

export interface Verification {
  verdict: string;
  confidence: number;
  explanation: string;
  supported_by: number[];
  contradicts: number[];
  created_at?: string | null;
}

export interface Claim {
  id: string;
  statement: string;
  status: "verified" | "partially_supported" | "unsupported" | "contradictory" | "unverified";
  confidence: number;
  claim_type: string;
  source_ids: string[];
  source_indexes: number[];
  agent_name?: string | null;
  task_title?: string | null;
  verification: Verification | null;
  created_at: string | null;
}

export interface Report {
  id: string;
  session_id: string;
  title: string;
  executive_summary: string;
  content_md: string;
  sections: { heading: string; markdown: string }[];
  word_count: number;
  version: number;
  status: string;
  created_at: string | null;
  updated_at: string | null;
  shares?: ShareLink[];
  session?: {
    id: string;
    question: string;
    domain: string;
    depth: string;
    demo_mode: boolean;
    quality: QualityReport | null;
    analysis: Analysis | null;
  };
}

export interface ShareLink {
  id: string;
  token: string;
  access: string;
  url: string;
  view_count: number;
  created_at: string | null;
  expires_at: string | null;
}

export interface QualityCheck {
  name: string;
  passed: boolean;
  detail: string;
}

export interface QualityIssue {
  severity: "high" | "medium" | "low";
  section: string;
  description: string;
}

export interface QualityReport {
  passed: boolean;
  score: number;
  checks: QualityCheck[];
  issues: QualityIssue[];
  revisions_requested: string[];
  revision_rounds?: number;
}

export interface Analysis {
  contradictions: {
    topic: string;
    claim_a: string;
    claim_b: string;
    source_indexes: number[];
    assessment: string;
  }[];
  perspectives: { perspective: string; summary: string }[];
  gaps: { gap: string; why_it_matters: string }[];
  limitations: string[];
  established: string[];
  speculative: string[];
  contradiction_summary: string;
  follow_up_tasks?: { title: string; objective: string; keywords: string[] }[];
}

export interface Plan {
  domain: string;
  strategy: string;
  research_questions: string[];
  objectives: string[];
  subtasks: { title: string; objective: string; keywords: string[] }[];
  expected_structure: string[];
  risks: string[];
}

export interface ActivityEvent {
  id: string;
  level: string;
  event_type: string;
  message: string;
  payload: Record<string, unknown>;
  agent_id: string | null;
  agent_name: string | null;
  agent_role: string | null;
  created_at: string | null;
}

export interface ResearchSession {
  id: string;
  question: string;
  domain: string;
  depth: Depth;
  status: SessionStatus;
  stage: string;
  progress: number;
  agent_count: number;
  time_budget_seconds: number;
  preferred_sources: string[];
  plan: Plan | null;
  analysis: Analysis | null;
  quality: QualityReport | null;
  error: string | null;
  demo_mode: boolean;
  tokens_used: number;
  sources_count: number;
  claims_count: number;
  iteration: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  report_id: string | null;
  report_title: string | null;
}

export interface SessionSnapshot {
  session: ResearchSession;
  agents: Agent[];
  tasks: ResearchTask[];
  sources: Source[];
  claims: Claim[];
  activity: ActivityEvent[];
}

export interface SessionListItem {
  id: string;
  question: string;
  domain: string | null;
  depth: Depth;
  status: SessionStatus;
  stage: string | null;
  progress: number;
  sources_count: number;
  claims_count: number;
  demo_mode: boolean;
  created_at: string | null;
  completed_at: string | null;
  report_id: string | null;
  report_title: string | null;
  quality_score: number | null;
}

export interface PaginatedSessions {
  items: SessionListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface DashboardStats {
  totals: {
    sessions: number;
    completed: number;
    reports: number;
    sources: number;
    claims: number;
    verified_claims: number;
    average_minutes: number;
    in_progress: number;
  };
  status_breakdown: Record<string, number>;
  verdicts: {
    verified: number;
    partially_supported: number;
    unsupported: number;
    contradictory: number;
    unverified: number;
  };
  activity: { date: string; sessions: number }[];
  recent: {
    id: string;
    question: string;
    status: SessionStatus;
    depth: string;
    progress: number;
    sources_count: number;
    claims_count: number;
    created_at: string | null;
    completed_at: string | null;
    report_id: string | null;
    demo_mode: boolean;
  }[];
  domains: { domain: string; count: number }[];
}

export interface UserSettings {
  llm_provider: string;
  llm_model: string;
  temperature: number;
  default_depth: Depth;
  default_agent_count: number;
  default_time_budget: number;
  preferred_sources: string[];
  language: string;
  auto_verify: boolean;
  updated_at?: string | null;
}

export interface ProviderStatus {
  llm_provider: string;
  llm_configured: boolean;
  llm_model: string;
  search_provider: string;
  search_configured: boolean;
  embedding_provider: string;
  demo_mode: boolean;
  max_agents: number;
  models: string[];
}

export interface MetaInfo {
  app_name: string;
  environment: string;
  providers: ProviderStatus;
  depths: { key: Depth; label: string; agents: number; eta: string; description: string }[];
}

export interface StreamEvent {
  type: string;
  timestamp?: string;
  data: Record<string, unknown>;
}

export interface SharedReportPayload {
  report: Report;
  session: {
    id: string;
    question: string;
    domain: string;
    depth: string;
    demo_mode: boolean;
    quality: QualityReport | null;
    analysis: Analysis | null;
    completed_at: string | null;
  };
  sources: Source[];
  claims: Claim[];
  share: { view_count: number; created_at: string | null };
}

export interface ReportVersion {
  id: string;
  version: number;
  title: string;
  content_md: string;
  change_note: string;
  created_by: string;
  created_at: string | null;
}
