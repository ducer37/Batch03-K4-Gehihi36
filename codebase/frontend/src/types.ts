export type Decision = "ANSWER" | "CLARIFY" | "ABSTAIN";
export type Authority = "official" | "community";
export type SourceKind = "announcement" | "sharing_thread";
export type ChunkKind = "announcement" | "thread_post" | "thread_reply" | "thread_summary";
export type SourceMode = "auto" | "official" | "sharing";
export type SyncStatus = "fresh" | "stale" | "syncing" | "failed" | "not_configured";
export type InspectorTab = "retrieval" | "citations" | "metrics";

export interface Scope {
  course: string;
  category: string;
  forum_channel_name: string;
  class_name: string;
}

export interface Citation {
  source_id?: string;
  chunk_id?: string;
  chunk_kind?: ChunkKind;
  title: string;
  authority: Authority;
  source_kind?: SourceKind;
  discord_deep_link: string;
  external_urls: string[];
}

export interface RetrievalResult {
  id: string;
  title: string;
  excerpt: string;
  score: number;
  authority: Authority;
  source_kind: SourceKind;
  chunk_kind: ChunkKind;
  scope: Scope;
}

export interface Metrics {
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number;
  retrieval_latency_ms: number;
  generation_latency_ms: number;
  total_latency_ms: number;
  sync_status: SyncStatus;
  route?: string;
  mode?: string;
  resolved_channel_ids?: string[];
  resolved_scope_filters?: Record<string, string>;
}

export interface FreshIndexResponse {
  id: string;
  query: string;
  title: string;
  timestamp: string;
  decision: Decision;
  answer: string;
  reason_code: string;
  citations: Citation[];
  results: RetrievalResult[];
  metrics: Metrics;
  citation_verification: "passed" | "failed" | "not_required";
  fallback_results?: RetrievalResult[];
}

export interface ChatSession extends FreshIndexResponse {
  streamed_answer: string;
  is_streaming?: boolean;
  trace_steps?: StreamStep[];
}

export interface SyncSummary {
  last_synced: string;
  indexed_documents: number;
  indexed_chunks: number;
  status: SyncStatus;
}

export type StepStatus = "ok" | "warn" | "stop" | "error" | "skip";

export interface StreamStep {
  order?: number;
  step_id?: string;
  label: string;
  detail: string;
  status?: StepStatus;
  duration_ms?: number;
  data?: Record<string, unknown>;
}
