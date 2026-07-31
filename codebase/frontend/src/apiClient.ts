import type {
  ChatSession,
  FreshIndexResponse,
  RetrievalResult,
  Scope,
  SourceMode,
  StepStatus,
  StreamStep,
  SyncSummary,
} from "./types";

interface EngineResponse {
  decision: "ANSWER" | "CLARIFY" | "ABSTAIN";
  answer: string;
  reason_code: string | null;
  citations: Array<Record<string, unknown>>;
  results: Array<Record<string, unknown>>;
  metrics: Record<string, unknown>;
  query_analysis: Record<string, unknown>;
  steps?: Array<Record<string, unknown>>;
}

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export async function fetchMeta(): Promise<SyncSummary> {
  const data = await request<{ sync: SyncSummary }>("/api/meta");
  return data.sync;
}

export async function sendChat(question: string, mode: SourceMode, scope: Scope): Promise<ChatSession> {
  const data = await request<EngineResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ question, mode, scope }),
  });
  return engineResponseToSession(data, question);
}

export async function streamChat(
  question: string,
  mode: SourceMode,
  scope: Scope,
  handlers: {
    onStep?: (step: StreamStep) => void;
    onToken?: (token: string) => void;
  },
): Promise<ChatSession> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, mode, scope }),
  });
  if (!response.ok || !response.body) {
    const text = await response.text();
    throw new Error(text || `Stream request failed: ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalSession: ChatSession | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";
    for (const rawEvent of events) {
      const parsed = parseSseEvent(rawEvent);
      if (!parsed) continue;
      if (parsed.event === "step") handlers.onStep?.(toStep(parsed.data as Record<string, unknown>));
      if (parsed.event === "token") handlers.onToken?.(asString((parsed.data as Record<string, unknown>).text));
      if (parsed.event === "error") throw new Error(asString((parsed.data as Record<string, unknown>).message) || "Stream failed");
      if (parsed.event === "final") finalSession = engineResponseToSession(parsed.data as EngineResponse, question);
    }
  }

  if (!finalSession) throw new Error("Stream ended without final payload.");
  return finalSession;
}

export async function syncDiscord(): Promise<SyncSummary> {
  const data = await request<{ sync: SyncSummary }>("/api/sync", { method: "POST" });
  return data.sync;
}

function parseSseEvent(raw: string): { event: string; data: unknown } | null {
  const eventLine = raw.split("\n").find((line) => line.startsWith("event:"));
  const dataLine = raw.split("\n").find((line) => line.startsWith("data:"));
  if (!eventLine || !dataLine) return null;
  return {
    event: eventLine.slice("event:".length).trim(),
    data: JSON.parse(dataLine.slice("data:".length).trim()),
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `API request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

function engineResponseToSession(response: EngineResponse, query: string): ChatSession {
  const metrics = response.metrics ?? {};
  const results = (response.results ?? []).map(resultToUi);
  const title = query.length > 42 ? `${query.slice(0, 39)}...` : query;
  const output: FreshIndexResponse = {
    id: `api-${Date.now()}`,
    query,
    title,
    timestamp: new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }),
    decision: response.decision,
    answer: response.answer,
    reason_code: response.reason_code ?? "OK",
    citations: (response.citations ?? []).map((item) => ({
      source_id: asString(item.source_id),
      chunk_id: asString(item.chunk_id),
      chunk_kind: asChunkKind(item.chunk_kind),
      title: asString(item.title) || "Discord source",
      authority: asAuthority(item.authority),
      source_kind: asSourceKind(item.source_kind),
      discord_deep_link: asString(item.discord_deep_link),
      external_urls: asStringArray(item.external_urls),
    })),
    results,
    fallback_results: response.decision === "ABSTAIN" ? results : undefined,
    citation_verification: response.decision === "ANSWER" ? "passed" : response.decision === "ABSTAIN" ? "failed" : "not_required",
    metrics: {
      input_tokens: asNumber(metrics.input_tokens),
      output_tokens: asNumber(metrics.output_tokens),
      estimated_cost_usd: asNumber(metrics.estimated_cost_usd),
      retrieval_latency_ms: asNumber(metrics.retrieval_latency_ms),
      generation_latency_ms: asNumber(metrics.generation_latency_ms),
      total_latency_ms: asNumber(metrics.total_latency_ms),
      sync_status: asSyncStatus(metrics.sync_status),
      route: asString(metrics.route),
      mode: asString(metrics.mode),
      resolved_channel_ids: asStringArray(metrics.resolved_channel_ids),
      resolved_scope_filters: typeof metrics.resolved_scope_filters === "object" && metrics.resolved_scope_filters
        ? (metrics.resolved_scope_filters as Record<string, string>)
        : {},
    },
  };
  return {
    ...output,
    streamed_answer: output.answer,
    trace_steps: (response.steps ?? []).map(toStep),
  };
}

function toStep(raw: Record<string, unknown>): StreamStep {
  return {
    order: typeof raw.order === "number" ? raw.order : undefined,
    step_id: asString(raw.step_id) || undefined,
    label: asString(raw.label) || "Step",
    detail: asString(raw.detail),
    status: asStepStatus(raw.status),
    duration_ms: asNumber(raw.duration_ms),
    data: typeof raw.data === "object" && raw.data ? (raw.data as Record<string, unknown>) : {},
  };
}

function asStepStatus(value: unknown): StepStatus {
  if (value === "warn" || value === "stop" || value === "error" || value === "skip") return value;
  return "ok";
}

function resultToUi(item: Record<string, unknown>): RetrievalResult {
  const scope = (typeof item.scope === "object" && item.scope ? item.scope : {}) as Record<string, unknown>;
  const id = asString(item.chunk_id) || asString(item.source_id) || `result-${Math.random()}`;
  return {
    id,
    title: asString(item.title) || "Discord source",
    excerpt: asString(item.excerpt),
    score: asNumber(item.score),
    authority: asAuthority(item.authority),
    source_kind: asSourceKind(item.source_kind) ?? (asChunkKind(item.chunk_kind) === "announcement" ? "announcement" : "sharing_thread"),
    chunk_kind: asChunkKind(item.chunk_kind),
    scope: {
      course: asString(scope.course) || "all",
      category: asString(scope.category) || "all",
      forum_channel_name: asString(scope.forum_channel_name) || "-",
      class_name: asString(scope.class_name) || "-",
    },
  };
}

function asString(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function asNumber(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function asAuthority(value: unknown) {
  return value === "official" ? "official" : "community";
}

function asChunkKind(value: unknown) {
  if (value === "announcement" || value === "thread_post" || value === "thread_reply" || value === "thread_summary") return value;
  return "thread_post";
}

function asSourceKind(value: unknown) {
  if (value === "announcement" || value === "sharing_thread") return value;
  return undefined;
}

function asSyncStatus(value: unknown) {
  if (value === "fresh" || value === "stale" || value === "syncing" || value === "failed" || value === "not_configured") return value;
  return "fresh";
}
