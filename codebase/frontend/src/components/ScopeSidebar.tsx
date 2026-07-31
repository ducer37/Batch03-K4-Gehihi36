import { DatabaseZap, MessageSquarePlus, Play, RefreshCw, TestTube2 } from "lucide-react";
import { DecisionBadge, SyncBadge } from "./Badges";
import type { DemoTestCase } from "../data/demoTestCases";
import type { ChatSession, SyncSummary } from "../types";

interface Props {
  sessions: ChatSession[];
  activeId: string;
  sync: SyncSummary;
  apiOnline: boolean;
  demoCases: DemoTestCase[];
  onSelectSession: (id: string) => void;
  onNewChat: () => void;
  onSync: () => void;
  onUseDemoCase: (question: string) => void;
  onRunDemoCase: (question: string) => void;
}

export function ScopeSidebar({
  sessions,
  activeId,
  sync,
  apiOnline,
  demoCases,
  onSelectSession,
  onNewChat,
  onSync,
  onUseDemoCase,
  onRunDemoCase,
}: Props) {
  return (
    <aside className="border-r border-line bg-[#ECE8DE] p-4 xl:h-screen xl:overflow-y-auto">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <p className="eyebrow">Fresh index</p>
          <h1 className="font-display text-xl font-semibold">Discord Knowledge Finder</h1>
        </div>
        <DatabaseZap className="text-blurple" size={23} />
      </div>

      <button className="primary-button mb-5 w-full justify-center" onClick={onNewChat}>
        <MessageSquarePlus size={17} />
        New chat
      </button>

      <section className="sidebar-section">
        <div className="flex items-center justify-between gap-3">
          <h2>Corpus status</h2>
          <SyncBadge status={sync.status} />
        </div>
        <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">
          Backend: {apiOnline ? "connected" : "mock fallback"}
        </p>
        {sync.status === "stale" && <p className="notice">Dữ liệu có thể chưa bao gồm thông báo mới nhất. Hãy sync lại.</p>}
        <div className="metric-strip">
          <MiniStat label="Last synced" value={sync.last_synced} />
          <MiniStat label="Indexed documents" value={sync.indexed_documents.toLocaleString("vi-VN")} />
          <MiniStat label="Indexed chunks" value={sync.indexed_chunks.toLocaleString("vi-VN")} />
        </div>
        <button className="secondary-button w-full justify-center" onClick={onSync} disabled={sync.status === "syncing"}>
          <RefreshCw className={sync.status === "syncing" ? "animate-spin" : ""} size={16} />
          Refresh index state
        </button>
      </section>

      <section className="sidebar-section">
        <div className="flex items-center justify-between gap-3">
          <h2>Demo test cases</h2>
          <TestTube2 className="text-blurple" size={17} />
        </div>
        <p className="text-xs leading-5 text-ink/55">Chọn nhanh câu hỏi và expected output để demo RAG.</p>
        <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
          {demoCases.map((testCase) => (
            <article key={testCase.id} className="demo-case-card">
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="demo-case-group">{testCase.group}</span>
                <div className="flex items-center gap-1">
                  <button
                    className="mini-action"
                    type="button"
                    onClick={() => onUseDemoCase(testCase.question)}
                    title="Đưa câu hỏi vào ô nhập"
                  >
                    Use
                  </button>
                  <button
                    className="mini-action mini-action-run"
                    type="button"
                    onClick={() => onRunDemoCase(testCase.question)}
                    title="Chạy test case này"
                  >
                    <Play size={12} />
                    Run
                  </button>
                </div>
              </div>
              <p className="text-sm font-semibold leading-5 text-ink">{testCase.question}</p>
              <p className="mt-2 rounded-[6px] bg-[#ECE8DE] px-2 py-1.5 text-xs leading-5 text-ink/65">
                {testCase.expected}
              </p>
            </article>
          ))}
        </div>
      </section>

      <section className="sidebar-section">
        <h2>Chat history</h2>
        <div className="space-y-2">
          {sessions.map((session) => (
            <button
              key={session.id}
              onClick={() => onSelectSession(session.id)}
              className={`history-item ${session.id === activeId ? "history-item-active" : ""}`}
            >
              <span className="line-clamp-1 font-medium">{session.title}</span>
              <span className="mt-2 flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-ink/50">{session.timestamp}</span>
                <DecisionBadge decision={session.decision} />
              </span>
            </button>
          ))}
        </div>
      </section>
    </aside>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">{label}</p>
      <p className="mt-1 font-mono text-sm text-ink">{value}</p>
    </div>
  );
}
