import { Bot, Clipboard, Loader2, Search, Send, StopCircle, Zap } from "lucide-react";
import { quickPrompts } from "../data/mockKnowledge";
import { DecisionBadge, SyncBadge } from "./Badges";
import type { ChatSession, SyncSummary } from "../types";

interface Props {
  session: ChatSession;
  input: string;
  sync: SyncSummary;
  apiOnline: boolean;
  onInputChange: (value: string) => void;
  onSubmit: (query?: string) => void;
  onStop: () => void;
}

export function ChatPanel({ session, input, sync, apiOnline, onInputChange, onSubmit, onStop }: Props) {
  return (
    <section className="flex min-h-screen min-w-0 flex-col border-r border-line bg-[#F8F6F0]">
      <header className="border-b border-line px-5 py-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="eyebrow">RAG workspace</p>
            <h2 className="font-display text-2xl font-semibold">Ask Discord knowledge</h2>
            <p className="mt-1 text-sm text-ink/62">Hỏi tự nhiên trên toàn bộ corpus Discord đã sync. Câu trả lời luôn kèm nguồn.</p>
          </div>
          <div className="scope-chip">{apiOnline ? "api connected" : "mock fallback"}</div>
        </div>
      </header>

      <div className="flex-1 overflow-y-auto px-5 py-5">
        <div className="mx-auto flex max-w-4xl flex-col gap-4">
          {sync.status === "stale" && (
            <div className="notice flex items-center gap-2">
              <Zap size={15} />
              Dữ liệu có thể chưa bao gồm thông báo mới nhất. Hãy sync lại.
            </div>
          )}

          {session.query ? (
            <>
              <div className="ml-auto max-w-[760px] rounded-[8px] bg-ink px-4 py-3 text-paper shadow-panel">
                {session.query}
              </div>
              <article className="answer-card">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span className="grid h-9 w-9 place-items-center rounded-[8px] bg-blurple text-white">
                      <Bot size={18} />
                    </span>
                    <DecisionBadge decision={session.decision} />
                    <SyncBadge status={session.metrics.sync_status} />
                    {session.is_streaming && (
                      <span className="inline-flex items-center gap-1 text-sm text-blurple">
                        <Loader2 className="animate-spin" size={15} />
                        Streaming
                      </span>
                    )}
                  </div>
                  {session.answer && (
                    <button className="ghost-button" onClick={() => navigator.clipboard.writeText(session.answer)}>
                      <Clipboard size={15} />
                      Copy answer
                    </button>
                  )}
                </div>

                {session.decision === "CLARIFY" && <p className="clarify-callout">{session.streamed_answer}</p>}
                {session.decision !== "CLARIFY" && (
                  <p className="whitespace-pre-wrap text-[15px] leading-7 text-ink/86">{session.streamed_answer}</p>
                )}

                {session.decision === "ABSTAIN" && (
                  <p className="mt-4 rounded-[8px] border border-amber/30 bg-amber/10 p-3 text-sm leading-6 text-ink/70">
                    Đây không phải lỗi hệ thống. Top nguồn gần nhất nằm ở panel phải; hãy hỏi cụ thể hơn hoặc sync lại nếu cần nguồn mới hơn.
                  </p>
                )}

                {session.trace_steps && session.trace_steps.length > 0 && (
                  <div className="mt-5 rounded-[8px] border border-line bg-[#F4F1EA] p-3">
                    <p className="mb-2 font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">Pipeline log</p>
                    <div className="space-y-2">
                      {session.trace_steps.map((step, index) => (
                        <div key={`${step.label}-${index}`} className="flex gap-2 text-sm leading-5">
                          <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-blurple" />
                          <p>
                            <span className="font-semibold">{step.label}</span>
                            <span className="text-ink/62"> - {step.detail}</span>
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </article>
            </>
          ) : (
            <div className="empty-workspace">
              <Search className="mx-auto text-blurple" size={34} />
              <h3 className="mt-3 font-display text-xl font-semibold">Hỏi một câu, hệ thống tự tìm nguồn trong Discord</h3>
              <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-ink/62">
                RAG engine sẽ retrieve từ snapshot đã index, kiểm tra đủ căn cứ và trả citation tới đúng Discord message/thread.
              </p>
            </div>
          )}
        </div>
      </div>

      <footer className="border-t border-line bg-[#EFEBE2] px-5 py-4">
        <div className="mx-auto max-w-4xl">
          <div className="mb-3 flex flex-wrap gap-2">
            {quickPrompts.map((prompt) => (
              <button key={prompt} className="prompt-chip" onClick={() => onSubmit(prompt)}>
                {prompt}
              </button>
            ))}
          </div>
          <div className="composer-shell">
            <textarea
              value={input}
              onChange={(event) => onInputChange(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  onSubmit();
                }
              }}
              placeholder="Hỏi deadline, link nộp bài, tài liệu hoặc thread đã từng được chia sẻ..."
              rows={3}
            />
            <div className="flex items-center gap-2">
              {session.is_streaming && (
                <button className="ghost-button" onClick={onStop}>
                  <StopCircle size={16} />
                  Stop
                </button>
              )}
              <button className="primary-button" onClick={() => onSubmit()} disabled={!input.trim()}>
                <Send size={16} />
                Ask
              </button>
            </div>
          </div>
        </div>
      </footer>
    </section>
  );
}
