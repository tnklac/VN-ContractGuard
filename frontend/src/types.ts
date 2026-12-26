export type UserRole = "employee" | "freelancer" | "employer";
export type ContractType = "auto" | "labor_contract" | "service_contract";
export type PipelineMode = "full" | "agentic_rag" | "simple_rag" | "zero_shot";
export type ProviderChoice = "default" | "heuristic" | "gemini" | "openai" | "ollama";
export type Severity = "LOW" | "MEDIUM" | "HIGH";
export type ViolationType = "ILLEGAL" | "UNFAVORABLE" | "SAFE";
export type RAGStrategy = "NO_RETRIEVAL" | "SIMPLE_RAG" | "AGENTIC_RAG";

export interface LegalCitation {
  law: string;
  law_short: string;
  article: string;
  summary: string;
  score: number;
}

export interface DebateSummary {
  advocate_view: string;
  counsel_view: string;
  judge_verdict: string;
  rounds: number;
}

export interface ClauseFinding {
  clause_id: string;
  original_text: string;
  category: string;
  severity: Severity;
  violation_type: ViolationType;
  legal_citations: LegalCitation[];
  debate_summary: DebateSummary | null;
  suggested_redline: string;
  confidence_score: number;
  rag_strategy_used: RAGStrategy;
  self_corrected: boolean;
}

export interface TraceEvent {
  step: string;
  agent: string;
  detail: string;
  metadata: Record<string, unknown>;
}

export interface AuditMetrics {
  latency_seconds: number;
  mcp_calls_total: number;
  mcp_calls_success: number;
  rag_retries_total: number;
  self_corrections: number;
  debate_triggered_count: number;
  estimated_tokens: number;
}

export interface AuditReport {
  contract_type: ContractType;
  user_role: UserRole;
  safety_score: number;
  overall_risk: Severity;
  illegal_count: number;
  unfavorable_count: number;
  safe_count: number;
  findings: ClauseFinding[];
  missing_mandatory_clauses: string[];
  reasoning_trace: TraceEvent[];
  metrics: AuditMetrics;
  pii_masked_count: number;
}

export interface AuditResponse {
  session_id: string;
  filename: string | null;
  provider_used: string;
  fast_model: string;
  reasoning_model: string;
  masked_text: string;
  report: AuditReport;
}

export interface HealthResponse {
  status: string;
  llm_provider: string;
  fast_model: string;
  reasoning_model: string;
  mcp: {
    transport: string;
    tools: string[];
    resources: string[];
    prompts: string[];
  };
}

export interface SampleContract {
  id: string;
  title: string;
  contract_type: ContractType;
  user_role: UserRole;
  text: string;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface FollowUpResponse {
  session_id: string;
  answer: string;
  history: { question: string; answer: string }[];
}
