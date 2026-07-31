import { useEffect, useMemo, useRef, useState } from "react";
import { fetchMeta, streamChat, syncDiscord } from "./apiClient";
import { ChatPanel } from "./components/ChatPanel";
import { InspectorPanel } from "./components/InspectorPanel";
import { ScopeSidebar } from "./components/ScopeSidebar";
import { findMockResponse, mockResponses, syncSummary } from "./data/mockKnowledge";
import { demoTestCases } from "./data/demoTestCases";
import type { ChatSession, InspectorTab, Scope, SyncSummary } from "./types";

const defaultRuntimeScope: Scope = {
  course: "all",
  category: "all",
  forum_channel_name: "",
  class_name: "",
};

const toSession = (response: (typeof mockResponses)[number]): ChatSession => ({
  ...response,
  streamed_answer: response.answer,
});

const makeSession = (response: ChatSession | (typeof mockResponses)[number], query: string): ChatSession => ({
  ...response,
  id: `${response.id}-${Date.now()}`,
  query,
  timestamp: "Bây giờ",
  streamed_answer: response.answer,
});

function App() {
  const [sessions, setSessions] = useState<ChatSession[]>(() => mockResponses.map(toSession));
  const [activeId, setActiveId] = useState(mockResponses[0].id);
  const [input, setInput] = useState("");
  const [sync, setSync] = useState<SyncSummary>(syncSummary);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("retrieval");
  const [apiOnline, setApiOnline] = useState(false);
  const streamRef = useRef<number | null>(null);

  const activeSession = useMemo(
    () => sessions.find((session) => session.id === activeId) ?? sessions[0],
    [activeId, sessions],
  );

  useEffect(() => {
    fetchMeta()
      .then((summary) => {
        setSync(summary);
        setApiOnline(true);
      })
      .catch(() => setApiOnline(false));

    return () => {
      if (streamRef.current) window.clearInterval(streamRef.current);
    };
  }, []);

  const startNewChat = () => {
    const base = mockResponses[2];
    const next: ChatSession = {
      ...base,
      id: `new-${Date.now()}`,
      query: "",
      title: "New chat",
      timestamp: "Bây giờ",
      answer: "",
      streamed_answer: "",
      citations: [],
      results: [],
      reason_code: "WAITING_FOR_QUERY",
      citation_verification: "not_required",
      metrics: { ...base.metrics, input_tokens: 0, output_tokens: 0, estimated_cost_usd: 0, total_latency_ms: 0 },
    };
    setSessions((current) => [next, ...current]);
    setActiveId(next.id);
  };

  const syncDiscordData = async () => {
    setSync((current) => ({ ...current, status: "syncing" }));
    try {
      const summary = await syncDiscord();
      setSync(summary);
      setApiOnline(true);
    } catch {
      setApiOnline(false);
      setSync({
        last_synced: "31/07/2026 09:40",
        indexed_documents: 456,
        indexed_chunks: 2348,
        status: "fresh",
      });
    }
  };

  const stopStreaming = () => {
    if (streamRef.current) {
      window.clearInterval(streamRef.current);
      streamRef.current = null;
    }
    setSessions((current) => current.map((item) => (item.id === activeId ? { ...item, is_streaming: false } : item)));
  };

  const useDemoCase = (question: string) => {
    setInput(question);
  };

  const submitQuery = async (nextQuery = input) => {
    const query = nextQuery.trim();
    if (!query) return;

    const pending = makeSession(
      {
        ...mockResponses[2],
        query,
        title: query.length > 42 ? `${query.slice(0, 39)}...` : query,
        answer: "Đang truy vấn RAG engine...",
        streamed_answer: "",
        metrics: { ...mockResponses[2].metrics, sync_status: sync.status },
        trace_steps: [],
      },
      query,
    );

    setInput("");
    setSessions((current) => [pending, ...current]);
    setActiveId(pending.id);

    let next: ChatSession;
    try {
      setSessions((current) =>
        current.map((item) => (item.id === pending.id ? { ...item, streamed_answer: "", is_streaming: true } : item)),
      );
      next = await streamChat(query, "auto", defaultRuntimeScope, {
        onStep: (step) => {
          setSessions((current) =>
            current.map((item) =>
              item.id === pending.id ? { ...item, trace_steps: [...(item.trace_steps ?? []), step] } : item,
            ),
          );
        },
        onToken: (token) => {
          setSessions((current) =>
            current.map((item) =>
              item.id === pending.id
                ? {
                    ...item,
                    streamed_answer: `${item.streamed_answer}${token}`,
                    is_streaming: true,
                  }
                : item,
            ),
          );
        },
      });
      setApiOnline(true);
    } catch {
      const response = findMockResponse(query);
      next = makeSession(
        {
          ...response,
          metrics: { ...response.metrics, sync_status: sync.status },
        },
        query,
      );
      setApiOnline(false);
      streamSession(pending.id, next.answer);
    }

    setSessions((current) =>
      current.map((item) =>
        item.id === pending.id
          ? {
              ...next,
              id: pending.id,
              streamed_answer: item.streamed_answer || next.answer,
              trace_steps: next.trace_steps?.length ? next.trace_steps : item.trace_steps,
              is_streaming: false,
            }
          : item,
      ),
    );
  };

  const streamSession = (sessionId: string, answer: string) => {
    let index = 0;
    streamRef.current = window.setInterval(() => {
      index += 6;
      setSessions((current) =>
        current.map((item) =>
          item.id === sessionId
            ? {
                ...item,
                streamed_answer: answer.slice(0, index),
                is_streaming: index < answer.length,
              }
            : item,
        ),
      );
      if (index >= answer.length && streamRef.current) {
        window.clearInterval(streamRef.current);
        streamRef.current = null;
      }
    }, 45);
  };

  return (
    <main className="min-h-screen bg-paper text-ink">
      <div className="grid min-h-screen grid-cols-1 xl:grid-cols-[336px_minmax(0,1fr)_424px]">
        <ScopeSidebar
          sessions={sessions}
          activeId={activeId}
          sync={sync}
          apiOnline={apiOnline}
          demoCases={demoTestCases}
          onSelectSession={setActiveId}
          onNewChat={startNewChat}
          onSync={syncDiscordData}
          onUseDemoCase={useDemoCase}
          onRunDemoCase={submitQuery}
        />
        <ChatPanel
          session={activeSession}
          input={input}
          sync={sync}
          apiOnline={apiOnline}
          onInputChange={setInput}
          onSubmit={submitQuery}
          onStop={stopStreaming}
        />
        <InspectorPanel session={activeSession} tab={inspectorTab} onTabChange={setInspectorTab} />
      </div>
    </main>
  );
}

export default App;
