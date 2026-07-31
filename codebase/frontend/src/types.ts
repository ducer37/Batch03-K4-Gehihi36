export type Decision = "ANSWER" | "CLARIFY" | "ABSTAIN";
export type Authority = "Official" | "Community";
export type ChunkKind = "announcement" | "thread_post" | "thread_reply" | "thread_summary";
export type InspectorTab = "sources" | "trace" | "metrics";
export type RouteMode = "auto" | "official" | "community";
export type StepStatus = "pending" | "running" | "passed" | "blocked";

export interface Citation {
  id: string;
  label: string;
  sourceId: string;
  quote: string;
}

export interface SourceChunk {
  id: string;
  title: string;
  authority: Authority;
  chunkKind: ChunkKind;
  score: number;
  excerpt: string;
  discordUrl: string;
  externalUrls?: string[];
  used: boolean;
  warnForDeadline?: boolean;
}

export interface TraceStep {
  name: string;
  status: StepStatus;
  detail: string;
}

export interface Metrics {
  tokenInput: number;
  tokenOutput: number;
  estimatedCost: string;
  latencyTotal: string;
  retrievalLatency: string;
  llmLatency: string;
  citationStatus: string;
  modelName: string;
  embeddingMode: string;
}

export interface EngineCase {
  id: string;
  query: string;
  title: string;
  timestamp: string;
  decision: Decision;
  answer: string;
  citations: Citation[];
  sources: SourceChunk[];
  trace: TraceStep[];
  telemetry: {
    intent: string;
    requiredAuthority: string;
    preferredAuthority: string;
    decision: Decision;
    reasonCode: string;
    selectedChunkIds: string[];
  };
  metrics: Metrics;
}

export interface ChatSession extends EngineCase {
  streamedAnswer: string;
  isStreaming?: boolean;
  isError?: boolean;
}
