import { Clock3, ExternalLink, FileSearch, Link2, ReceiptText, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { AuthorityBadge, DecisionBadge } from "./Badges";
import type { ChatSession, InspectorTab, RetrievalResult } from "../types";
import { cleanDiscordText, compactScope } from "../textFormat";

interface Props {
  session: ChatSession;
  tab: InspectorTab;
  onTabChange: (tab: InspectorTab) => void;
}

export function InspectorPanel({ session, tab, onTabChange }: Props) {
  return (
    <aside className="bg-[#F4F1EA] p-4 xl:h-screen xl:overflow-y-auto">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <p className="eyebrow">Evidence console</p>
          <h2 className="font-display text-xl font-semibold">Decision & sources</h2>
        </div>
        <DecisionBadge decision={session.decision} />
      </div>

      <div className="mb-4 grid grid-cols-3 gap-2">
        {(["retrieval", "citations", "metrics"] as InspectorTab[]).map((item) => (
          <button key={item} className={`tab-button ${tab === item ? "tab-active" : ""}`} onClick={() => onTabChange(item)}>
            {item}
          </button>
        ))}
      </div>

      <div className="mb-4 rounded-[8px] border border-line bg-paper p-3">
        <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">reason_code</p>
        <p className="mt-1 break-words font-mono text-sm">{session.reason_code}</p>
      </div>

      {tab === "retrieval" && <RetrievalTab session={session} />}
      {tab === "citations" && <CitationTab session={session} />}
      {tab === "metrics" && <MetricsTab session={session} />}
    </aside>
  );
}

function RetrievalTab({ session }: { session: ChatSession }) {
  return (
    <div className="space-y-3">
      {session.results.map((result) => (
        <ResultCard key={result.id} result={result} />
      ))}
      {session.results.length === 0 && <EmptyInspector title="No chunks yet" text="Run a query to inspect retrieval results." />}
    </div>
  );
}

function ResultCard({ result }: { result: RetrievalResult }) {
  const scopeLabel = compactScope(result.scope);
  return (
    <article className="result-card">
      <div className="mb-3 flex items-start justify-between gap-3">
        <h3 className="text-sm font-semibold leading-5">{cleanDiscordText(result.title)}</h3>
        <span className="font-mono text-xs text-ink/55">{result.score.toFixed(2)}</span>
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        <AuthorityBadge authority={result.authority} />
        <span className="badge-neutral">{result.source_kind}</span>
        <span className="badge-neutral">{result.chunk_kind}</span>
      </div>
      <p className="text-sm leading-6 text-ink/70">{cleanDiscordText(result.excerpt)}</p>
      <p className="mt-3 rounded-[8px] border border-line bg-[#ECE8DE] px-3 py-2 font-mono text-xs text-ink/62">
        {scopeLabel}
      </p>
    </article>
  );
}

function CitationTab({ session }: { session: ChatSession }) {
  if (session.citations.length === 0) {
    return (
      <div className="space-y-3">
        <EmptyInspector title="No accepted citation" text="CLARIFY and ABSTAIN do not produce accepted answer citations." />
        {session.fallback_results?.map((result) => <ResultCard key={result.id} result={result} />)}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div
        className={`rounded-[8px] border p-3 text-sm ${
          session.citation_verification === "passed"
            ? "border-verified/30 bg-verified/10 text-verified"
            : "border-amber/35 bg-amber/10 text-amber"
        }`}
      >
        <div className="flex items-center gap-2">
          <ShieldCheck size={16} />
          Citation verification: {session.citation_verification}
        </div>
      </div>
      {session.citations.map((citation) => (
        <article key={citation.discord_deep_link} className="result-card">
          <div className="mb-3 flex items-start justify-between gap-3">
            <h3 className="text-sm font-semibold leading-5">{cleanDiscordText(citation.title)}</h3>
            <AuthorityBadge authority={citation.authority} />
          </div>
          <div className="flex flex-wrap gap-2">
            <a className="ghost-button" href={citation.discord_deep_link} target="_blank" rel="noreferrer">
              <ExternalLink size={14} />
              Discord source
            </a>
            {citation.external_urls.map((url) => (
              <a key={url} className="ghost-button" href={url} target="_blank" rel="noreferrer">
                <Link2 size={14} />
                External link
              </a>
            ))}
          </div>
        </article>
      ))}
    </div>
  );
}

function MetricsTab({ session }: { session: ChatSession }) {
  const metrics = session.metrics;
  return (
    <div className="grid gap-3">
      <Metric icon={<ReceiptText size={16} />} label="Input tokens" value={metrics.input_tokens.toLocaleString("vi-VN")} />
      <Metric icon={<ReceiptText size={16} />} label="Output tokens" value={metrics.output_tokens.toLocaleString("vi-VN")} />
      <Metric icon={<ReceiptText size={16} />} label="Estimated cost" value={`$${metrics.estimated_cost_usd.toFixed(4)}`} />
      <Metric icon={<Clock3 size={16} />} label="Retrieval latency" value={`${metrics.retrieval_latency_ms}ms`} />
      <Metric icon={<Clock3 size={16} />} label="Generation latency" value={`${metrics.generation_latency_ms}ms`} />
      <Metric icon={<Clock3 size={16} />} label="Total latency" value={`${metrics.total_latency_ms}ms`} />
      <Metric icon={<ShieldCheck size={16} />} label="Citation verification" value={session.citation_verification} />
      <Metric icon={<FileSearch size={16} />} label="Sync status" value={metrics.sync_status} />
    </div>
  );
}

function Metric({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <div className="metric-card">
      <span className="text-blurple">{icon}</span>
      <div>
        <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">{label}</p>
        <p className="mt-1 font-mono text-sm">{value}</p>
      </div>
    </div>
  );
}

function EmptyInspector({ title, text }: { title: string; text: string }) {
  return (
    <div className="rounded-[8px] border border-dashed border-line bg-paper p-4 text-center">
      <FileSearch className="mx-auto mb-2 text-ink/35" size={26} />
      <h3 className="font-semibold">{title}</h3>
      <p className="mt-1 text-sm leading-6 text-ink/60">{text}</p>
    </div>
  );
}
