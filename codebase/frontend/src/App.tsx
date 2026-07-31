import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronLeft,
  Clipboard,
  Copy,
  ExternalLink,
  FileSearch,
  Loader2,
  Menu,
  MessageSquarePlus,
  Radio,
  Send,
  ShieldCheck,
  StopCircle,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { findMockCase, mockCases } from "./data/mockKnowledge";
import type { ChatSession, Decision, EngineCase, InspectorTab, RouteMode, SourceChunk, StepStatus } from "./types";

const routeLabels: Record<RouteMode, string> = {
  auto: "Auto route",
  official: "Chỉ Thông báo",
  community: "Chỉ Chia sẻ",
};

const decisionTone: Record<Decision, string> = {
  ANSWER: "text-verified bg-verified/10 border-verified/25",
  CLARIFY: "text-blurple bg-blurple/10 border-blurple/25",
  ABSTAIN: "text-amber bg-amber/10 border-amber/25",
};

const stepTone: Record<StepStatus, string> = {
  pending: "bg-stone-300 text-ink/60",
  running: "bg-blurple text-white",
  passed: "bg-verified text-white",
  blocked: "bg-amber text-white",
};

const makeSession = (engineCase: EngineCase): ChatSession => ({
  ...engineCase,
  id: `${engineCase.id}-${Date.now()}`,
  streamedAnswer: engineCase.answer,
});

function App() {
  const [sessions, setSessions] = useState<ChatSession[]>(() =>
    mockCases.map((item) => ({ ...item, streamedAnswer: item.answer })),
  );
  const [activeId, setActiveId] = useState(mockCases[0].id);
  const [input, setInput] = useState("");
  const [routeMode, setRouteMode] = useState<RouteMode>("auto");
  const [streamingEnabled, setStreamingEnabled] = useState(true);
  const [tab, setTab] = useState<InspectorTab>("sources");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [copyNote, setCopyNote] = useState("");
  const streamRef = useRef<number | null>(null);

  const activeSession = useMemo(
    () => sessions.find((session) => session.id === activeId) ?? sessions[0],
    [activeId, sessions],
  );

  useEffect(() => {
    return () => stopStreaming();
  }, []);

  const stopStreaming = () => {
    if (streamRef.current) {
      window.clearInterval(streamRef.current);
      streamRef.current = null;
    }
    setSessions((current) => current.map((item) => (item.id === activeId ? { ...item, isStreaming: false } : item)));
  };

  const copyText = async (text: string, note: string) => {
    await navigator.clipboard.writeText(text);
    setCopyNote(note);
    window.setTimeout(() => setCopyNote(""), 1600);
  };

  const startNewChat = () => {
    const emptyCase: ChatSession = {
      ...mockCases[2],
      id: `new-${Date.now()}`,
      title: "Chat mới",
      query: "",
      timestamp: "Bây giờ",
      answer: "",
      streamedAnswer: "",
      citations: [],
      sources: [],
      trace: [],
      telemetry: {
        intent: "waiting",
        requiredAuthority: "unknown",
        preferredAuthority: routeMode,
        decision: "CLARIFY",
        reasonCode: "NEW_CHAT",
        selectedChunkIds: [],
      },
      metrics: {
        tokenInput: 0,
        tokenOutput: 0,
        estimatedCost: "$0.0000",
        latencyTotal: "-",
        retrievalLatency: "-",
        llmLatency: "-",
        citationStatus: "not started",
        modelName: "mock-engine",
        embeddingMode: "local hashing",
      },
    };
    setSessions((current) => [emptyCase, ...current]);
    setActiveId(emptyCase.id);
    setSidebarOpen(false);
  };

  const submitQuery = () => {
    const query = input.trim();
    if (!query) return;

    if (query.toLowerCase().includes("lỗi") || query.toLowerCase().includes("error")) {
      const failed: ChatSession = {
        ...mockCases[3],
        id: `error-${Date.now()}`,
        query,
        title: "Backend lỗi",
        timestamp: "Bây giờ",
        decision: "ABSTAIN",
        answer: "Mock API đang lỗi. Hãy thử gửi lại hoặc chọn một case mẫu trong lịch sử.",
        streamedAnswer: "Mock API đang lỗi. Hãy thử gửi lại hoặc chọn một case mẫu trong lịch sử.",
        isError: true,
      };
      setSessions((current) => [failed, ...current]);
      setActiveId(failed.id);
      setInput("");
      return;
    }

    const matched = findMockCase(query);
    const next = makeSession({
      ...matched,
      query,
      timestamp: "Bây giờ",
      telemetry: {
        ...matched.telemetry,
        preferredAuthority: routeMode === "auto" ? matched.telemetry.preferredAuthority : routeMode,
      },
    });
    setSessions((current) => [next, ...current]);
    setActiveId(next.id);
    setInput("");

    if (!streamingEnabled) return;
    setSessions((current) => current.map((item) => (item.id === next.id ? { ...item, streamedAnswer: "", isStreaming: true } : item)));
    let index = 0;
    streamRef.current = window.setInterval(() => {
      index += 5;
      setSessions((current) =>
        current.map((item) =>
          item.id === next.id
            ? {
                ...item,
                streamedAnswer: next.answer.slice(0, index),
                isStreaming: index < next.answer.length,
              }
            : item,
        ),
      );
      if (index >= next.answer.length && streamRef.current) {
        window.clearInterval(streamRef.current);
        streamRef.current = null;
      }
    }, 55);
  };

  return (
    <main className="min-h-screen bg-paper text-ink">
      <div className="flex min-h-screen">
        <Sidebar
          sessions={sessions}
          activeId={activeId}
          onSelect={(id) => {
            setActiveId(id);
            setSidebarOpen(false);
          }}
          onNew={startNewChat}
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
        />

        <section className="flex min-w-0 flex-1 flex-col border-x border-line/80">
          <Header onOpenSidebar={() => setSidebarOpen(true)} onOpenInspector={() => setInspectorOpen(true)} />
          <ChatWorkspace
            session={activeSession}
            input={input}
            routeMode={routeMode}
            streamingEnabled={streamingEnabled}
            copyNote={copyNote}
            setInput={setInput}
            setRouteMode={setRouteMode}
            setStreamingEnabled={setStreamingEnabled}
            onSubmit={submitQuery}
            onStop={stopStreaming}
            onCopy={copyText}
          />
        </section>

        <Inspector
          session={activeSession}
          tab={tab}
          setTab={setTab}
          isOpen={inspectorOpen}
          onClose={() => setInspectorOpen(false)}
          onCopy={copyText}
        />
      </div>
    </main>
  );
}

function Header({ onOpenSidebar, onOpenInspector }: { onOpenSidebar: () => void; onOpenInspector: () => void }) {
  return (
    <header className="flex items-center justify-between gap-3 border-b border-line bg-paper/95 px-4 py-4 backdrop-blur lg:px-6">
      <button className="icon-button lg:hidden" onClick={onOpenSidebar} aria-label="Mở lịch sử chat">
        <Menu size={19} />
      </button>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <FileSearch className="text-blurple" size={22} />
          <h1 className="font-display text-xl font-semibold tracking-normal sm:text-2xl">Discord Knowledge Finder</h1>
        </div>
        <p className="mt-1 text-sm text-ink/62">Tìm thread Chia sẻ và thông báo chính thức có citation.</p>
      </div>
      <button className="icon-button xl:hidden" onClick={onOpenInspector} aria-label="Mở nguồn kiểm chứng">
        <Radio size={19} />
      </button>
    </header>
  );
}

function Sidebar({
  sessions,
  activeId,
  onSelect,
  onNew,
  isOpen,
  onClose,
}: {
  sessions: ChatSession[];
  activeId: string;
  onSelect: (id: string) => void;
  onNew: () => void;
  isOpen: boolean;
  onClose: () => void;
}) {
  return (
    <>
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[300px] transform border-r border-line bg-[#ECE8DE] transition-transform duration-200 lg:static lg:translate-x-0 ${
          isOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-full flex-col p-4">
          <div className="mb-4 flex items-center justify-between">
            <span className="font-mono text-xs uppercase tracking-[0.18em] text-ink/55">Chat history</span>
            <button className="icon-button lg:hidden" onClick={onClose} aria-label="Đóng lịch sử">
              <X size={17} />
            </button>
          </div>
          <button className="primary-button mb-5 w-full justify-center" onClick={onNew}>
            <MessageSquarePlus size={17} />
            Chat mới
          </button>
          <div className="space-y-2 overflow-y-auto pr-1">
            {sessions.length === 0 ? (
              <EmptyState title="Chưa có lịch sử" text="Gửi câu hỏi đầu tiên để bắt đầu lưu phiên kiểm chứng." />
            ) : (
              sessions.map((session) => (
                <button
                  key={session.id}
                  onClick={() => onSelect(session.id)}
                  className={`history-item ${session.id === activeId ? "history-item-active" : ""}`}
                >
                  <span className="line-clamp-2 text-left font-medium">{session.title || "Chat mới"}</span>
                  <span className="mt-2 flex items-center justify-between gap-2 text-xs text-ink/55">
                    <span>{session.timestamp}</span>
                    <span className={`rounded-full border px-2 py-0.5 font-mono text-[10px] ${decisionTone[session.decision]}`}>
                      {session.decision}
                    </span>
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      </aside>
      {isOpen && <button className="fixed inset-0 z-30 bg-ink/30 lg:hidden" onClick={onClose} aria-label="Đóng drawer" />}
    </>
  );
}

function ChatWorkspace({
  session,
  input,
  routeMode,
  streamingEnabled,
  copyNote,
  setInput,
  setRouteMode,
  setStreamingEnabled,
  onSubmit,
  onStop,
  onCopy,
}: {
  session: ChatSession;
  input: string;
  routeMode: RouteMode;
  streamingEnabled: boolean;
  copyNote: string;
  setInput: (value: string) => void;
  setRouteMode: (mode: RouteMode) => void;
  setStreamingEnabled: (value: boolean) => void;
  onSubmit: () => void;
  onStop: () => void;
  onCopy: (text: string, note: string) => void;
}) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex-1 overflow-y-auto px-4 py-5 lg:px-8">
        {!session.query && !session.answer ? (
          <EmptyState
            title="Sẵn sàng kiểm chứng Discord"
            text="Thử hỏi deadline, link chính thức, hoặc thread Chia sẻ. Case mẫu đã có trong lịch sử bên trái."
          />
        ) : (
          <div className="mx-auto flex max-w-4xl flex-col gap-5">
            <div className="ml-auto max-w-[780px] rounded-[8px] bg-ink px-4 py-3 text-paper shadow-panel">
              {session.query}
            </div>
            <article className={`answer-card ${session.isError ? "border-amber bg-amber/10" : ""}`}>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="grid h-8 w-8 place-items-center rounded-[8px] bg-blurple text-white">
                    <Bot size={17} />
                  </span>
                  <span className={`rounded-full border px-3 py-1 font-mono text-xs ${decisionTone[session.decision]}`}>
                    {session.decision}
                  </span>
                  {session.isStreaming && (
                    <span className="flex items-center gap-1 text-sm text-blurple">
                      <Loader2 className="animate-spin" size={15} />
                      Đang streaming
                    </span>
                  )}
                </div>
                {session.streamedAnswer && (
                  <button className="ghost-button" onClick={() => onCopy(session.answer, "Đã copy answer")}>
                    <Copy size={15} />
                    Copy answer
                  </button>
                )}
              </div>
              <p className="whitespace-pre-wrap text-[15px] leading-7 text-ink/86">{session.streamedAnswer}</p>
              {session.citations.length > 0 && (
                <div className="mt-5 flex flex-wrap gap-2">
                  {session.citations.map((citation) => (
                    <button
                      key={citation.id}
                      className="citation-chip"
                      onClick={() => onCopy(citation.quote, "Đã copy citation")}
                    >
                      <ShieldCheck size={14} />
                      [{citation.label}]
                    </button>
                  ))}
                </div>
              )}
              {session.decision === "ABSTAIN" && session.sources.length > 0 && (
                <div className="mt-5 rounded-[8px] border border-amber/35 bg-amber/10 p-3 text-sm text-ink/72">
                  Các nguồn gần nhất đã được đưa sang inspector để bạn tự kiểm tra, chưa dùng để chốt câu trả lời.
                </div>
              )}
            </article>
          </div>
        )}
      </div>
      <Composer
        input={input}
        routeMode={routeMode}
        streamingEnabled={streamingEnabled}
        isStreaming={Boolean(session.isStreaming)}
        copyNote={copyNote}
        setInput={setInput}
        setRouteMode={setRouteMode}
        setStreamingEnabled={setStreamingEnabled}
        onSubmit={onSubmit}
        onStop={onStop}
      />
    </div>
  );
}

function Composer({
  input,
  routeMode,
  streamingEnabled,
  isStreaming,
  copyNote,
  setInput,
  setRouteMode,
  setStreamingEnabled,
  onSubmit,
  onStop,
}: {
  input: string;
  routeMode: RouteMode;
  streamingEnabled: boolean;
  isStreaming: boolean;
  copyNote: string;
  setInput: (value: string) => void;
  setRouteMode: (mode: RouteMode) => void;
  setStreamingEnabled: (value: boolean) => void;
  onSubmit: () => void;
  onStop: () => void;
}) {
  return (
    <div className="border-t border-line bg-[#EFEBE2] px-4 py-4 lg:px-8">
      <div className="mx-auto max-w-4xl">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div className="segmented" role="group" aria-label="Chọn nguồn tìm kiếm">
            {(Object.keys(routeLabels) as RouteMode[]).map((mode) => (
              <button key={mode} className={routeMode === mode ? "selected" : ""} onClick={() => setRouteMode(mode)}>
                {routeLabels[mode]}
              </button>
            ))}
          </div>
          <label className="flex items-center gap-2 text-sm text-ink/70">
            <input
              className="h-4 w-4 accent-blurple"
              type="checkbox"
              checked={streamingEnabled}
              onChange={(event) => setStreamingEnabled(event.target.checked)}
            />
            Streaming
          </label>
        </div>
        <div className="composer-shell">
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                onSubmit();
              }
            }}
            placeholder="Hỏi về deadline, link thông báo, hoặc thread Chia sẻ..."
            rows={3}
          />
          <div className="flex items-center gap-2">
            {isStreaming && (
              <button className="ghost-button" onClick={onStop}>
                <StopCircle size={16} />
                Dừng
              </button>
            )}
            <button className="primary-button" onClick={onSubmit} disabled={!input.trim()}>
              <Send size={16} />
              Gửi
            </button>
          </div>
        </div>
        {copyNote && <p className="mt-2 text-right text-sm text-verified">{copyNote}</p>}
      </div>
    </div>
  );
}

function Inspector({
  session,
  tab,
  setTab,
  isOpen,
  onClose,
  onCopy,
}: {
  session: ChatSession;
  tab: InspectorTab;
  setTab: (tab: InspectorTab) => void;
  isOpen: boolean;
  onClose: () => void;
  onCopy: (text: string, note: string) => void;
}) {
  return (
    <aside
      className={`fixed inset-x-0 bottom-0 z-50 max-h-[86vh] transform overflow-hidden rounded-t-[12px] border border-line bg-[#F4F1EA] shadow-panel transition-transform xl:static xl:h-screen xl:max-h-none xl:w-[390px] xl:translate-y-0 xl:rounded-none xl:border-y-0 xl:border-r-0 ${
        isOpen ? "translate-y-0" : "translate-y-full xl:translate-y-0"
      }`}
    >
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between border-b border-line px-4 py-4">
          <div>
            <p className="font-mono text-xs uppercase tracking-[0.18em] text-ink/50">Evidence rail</p>
            <h2 className="font-display text-lg font-semibold">Nguồn & telemetry</h2>
          </div>
          <button className="icon-button xl:hidden" onClick={onClose} aria-label="Đóng nguồn kiểm chứng">
            <ChevronLeft size={18} />
          </button>
        </div>
        <div className="flex border-b border-line p-2">
          {(["sources", "trace", "metrics"] as InspectorTab[]).map((item) => (
            <button key={item} className={`tab-button ${tab === item ? "tab-active" : ""}`} onClick={() => setTab(item)}>
              {item === "sources" ? "Sources" : item === "trace" ? "Trace" : "Metrics"}
            </button>
          ))}
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {tab === "sources" && <SourcesTab session={session} onCopy={onCopy} />}
          {tab === "trace" && <TraceTab session={session} />}
          {tab === "metrics" && <MetricsTab session={session} />}
        </div>
      </div>
    </aside>
  );
}

function SourcesTab({ session, onCopy }: { session: ChatSession; onCopy: (text: string, note: string) => void }) {
  if (session.sources.length === 0) {
    return <EmptyState title="Chưa có nguồn" text="Nguồn sẽ xuất hiện sau khi engine truy xuất được chunk phù hợp." />;
  }
  return (
    <div className="space-y-3">
      {session.sources.map((source) => (
        <SourceCard key={source.id} source={source} onCopy={onCopy} />
      ))}
    </div>
  );
}

function SourceCard({ source, onCopy }: { source: SourceChunk; onCopy: (text: string, note: string) => void }) {
  return (
    <article className={`source-card ${source.used ? "source-card-used" : ""}`}>
      <div className="mb-3 flex items-start justify-between gap-3">
        <h3 className="text-sm font-semibold leading-5">{source.title}</h3>
        {source.used && <CheckCircle2 className="shrink-0 text-verified" size={17} />}
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        <Badge authority={source.authority} />
        <span className="badge-neutral">{source.chunkKind}</span>
        <span className="badge-neutral font-mono">score {source.score.toFixed(2)}</span>
      </div>
      <p className="text-sm leading-6 text-ink/70">{source.excerpt}</p>
      {source.warnForDeadline && (
        <div className="mt-3 flex gap-2 rounded-[8px] border border-amber/35 bg-amber/10 p-2 text-xs leading-5 text-ink/72">
          <AlertTriangle className="mt-0.5 shrink-0 text-amber" size={15} />
          Nguồn cộng đồng - không dùng để xác nhận deadline.
        </div>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        <a className="ghost-button" href={source.discordUrl} target="_blank" rel="noreferrer">
          <ExternalLink size={14} />
          Mở nguồn Discord
        </a>
        <button className="ghost-button" onClick={() => onCopy(source.excerpt, "Đã copy citation")}>
          <Clipboard size={14} />
          Copy citation
        </button>
        <button className="ghost-button">Feedback: citation sai</button>
      </div>
      {source.externalUrls?.length ? (
        <div className="mt-3 space-y-1 font-mono text-xs text-blurple">
          {source.externalUrls.map((url) => (
            <a key={url} className="block truncate hover:underline" href={url} target="_blank" rel="noreferrer">
              {url}
            </a>
          ))}
        </div>
      ) : null}
    </article>
  );
}

function TraceTab({ session }: { session: ChatSession }) {
  return (
    <div className="space-y-5">
      <div className="telemetry-grid">
        <Meta label="intent" value={session.telemetry.intent} />
        <Meta label="required_authority" value={session.telemetry.requiredAuthority} />
        <Meta label="preferred_authority" value={session.telemetry.preferredAuthority} />
        <Meta label="decision" value={session.telemetry.decision} />
        <Meta label="reason_code" value={session.telemetry.reasonCode} />
        <Meta label="selected chunk ids" value={session.telemetry.selectedChunkIds.join(", ") || "-"} />
      </div>
      <div className="relative space-y-3 before:absolute before:left-[13px] before:top-2 before:h-[calc(100%-18px)] before:w-px before:bg-line">
        {session.trace.map((step) => (
          <div key={step.name} className="relative flex gap-3">
            <span className={`mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full font-mono text-[10px] ${stepTone[step.status]}`}>
              {step.status === "running" ? <Loader2 className="animate-spin" size={13} /> : ""}
            </span>
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.12em] text-ink/54">{step.status}</p>
              <h3 className="font-medium">{step.name}</h3>
              <p className="mt-1 text-sm leading-6 text-ink/66">{step.detail}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function MetricsTab({ session }: { session: ChatSession }) {
  return (
    <div className="telemetry-grid">
      <Meta label="Token input" value={session.metrics.tokenInput.toLocaleString("vi-VN")} />
      <Meta label="Token output" value={session.metrics.tokenOutput.toLocaleString("vi-VN")} />
      <Meta label="Estimated cost" value={session.metrics.estimatedCost} />
      <Meta label="Latency total" value={session.metrics.latencyTotal} />
      <Meta label="Retrieval latency" value={session.metrics.retrievalLatency} />
      <Meta label="LLM latency" value={session.metrics.llmLatency} />
      <Meta label="Citation verification status" value={session.metrics.citationStatus} />
      <Meta label="Model name" value={session.metrics.modelName} />
      <Meta label="Embedding mode" value={session.metrics.embeddingMode} />
    </div>
  );
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[8px] border border-line bg-paper p-3">
      <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">{label}</p>
      <p className="mt-1 break-words font-mono text-sm text-ink">{value}</p>
    </div>
  );
}

function Badge({ authority }: { authority: SourceChunk["authority"] }) {
  return (
    <span className={`rounded-full border px-2.5 py-1 text-xs ${authority === "Official" ? "border-verified/25 bg-verified/10 text-verified" : "border-blurple/25 bg-blurple/10 text-blurple"}`}>
      {authority}
    </span>
  );
}

function EmptyState({ title, text }: { title: string; text: string }) {
  return (
    <div className="grid min-h-[220px] place-items-center rounded-[8px] border border-dashed border-line bg-paper/50 p-6 text-center">
      <div>
        <FileSearch className="mx-auto mb-3 text-ink/35" size={30} />
        <h2 className="font-display text-lg font-semibold">{title}</h2>
        <p className="mx-auto mt-2 max-w-sm text-sm leading-6 text-ink/60">{text}</p>
      </div>
    </div>
  );
}

export default App;
