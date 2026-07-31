import { AlertTriangle, Check, ChevronDown, ChevronRight, Loader2, Octagon, X } from "lucide-react";
import { useState } from "react";
import type { StepStatus, StreamStep } from "../types";

interface Props {
  steps: StreamStep[];
  isRunning?: boolean;
}

const statusStyle: Record<StepStatus, { dot: string; icon: typeof Check; text: string }> = {
  ok: { dot: "border-verified/40 bg-verified/12 text-verified", icon: Check, text: "text-ink" },
  warn: { dot: "border-amber/45 bg-amber/12 text-amber", icon: AlertTriangle, text: "text-ink" },
  stop: { dot: "border-amber/45 bg-amber/20 text-amber", icon: Octagon, text: "text-ink" },
  error: { dot: "border-red-500/45 bg-red-500/12 text-red-600", icon: X, text: "text-red-700" },
  skip: { dot: "border-line bg-[#ECE8DE] text-ink/45", icon: ChevronRight, text: "text-ink/55" },
};

export function PipelineTimeline({ steps, isRunning }: Props) {
  const [expanded, setExpanded] = useState(true);
  if (steps.length === 0 && !isRunning) return null;

  const totalMs = steps.reduce((sum, step) => sum + (step.duration_ms ?? 0), 0);

  return (
    <section className="mt-5 rounded-[8px] border border-line bg-[#F4F1EA] p-3">
      <button
        className="flex w-full items-center justify-between gap-3 text-left"
        onClick={() => setExpanded((value) => !value)}
        aria-expanded={expanded}
      >
        <span className="flex items-center gap-2">
          {expanded ? <ChevronDown size={14} className="text-ink/45" /> : <ChevronRight size={14} className="text-ink/45" />}
          <span className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink/45">Pipeline log</span>
        </span>
        <span className="font-mono text-[11px] text-ink/45">
          {steps.length} bước · {totalMs}ms
        </span>
      </button>

      {expanded && (
        <ol className="mt-3 space-y-0">
          {steps.map((step, index) => (
            <StepRow key={`${step.step_id ?? step.label}-${index}`} step={step} isLast={index === steps.length - 1 && !isRunning} />
          ))}
          {isRunning && (
            <li className="flex items-center gap-3 pl-0.5 text-sm text-blurple">
              <span className="grid h-6 w-6 place-items-center rounded-full border border-blurple/40 bg-blurple/10">
                <Loader2 size={13} className="animate-spin" />
              </span>
              Đang xử lý bước tiếp theo...
            </li>
          )}
        </ol>
      )}
    </section>
  );
}

function StepRow({ step, isLast }: { step: StreamStep; isLast: boolean }) {
  const style = statusStyle[step.status ?? "ok"];
  const Icon = style.icon;
  const entries = Object.entries(step.data ?? {}).filter(([, value]) => value !== null && value !== undefined && value !== "");

  return (
    <li className="relative flex gap-3 pb-3 last:pb-0">
      {!isLast && <span className="absolute left-3 top-6 h-full w-px -translate-x-1/2 bg-line" aria-hidden />}
      <span className={`relative z-10 grid h-6 w-6 shrink-0 place-items-center rounded-full border ${style.dot}`}>
        <Icon size={13} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <p className={`text-sm font-semibold leading-6 ${style.text}`}>
            <span className="mr-1.5 font-mono text-[11px] text-ink/40">{String(step.order ?? 0).padStart(2, "0")}</span>
            {step.label}
          </p>
          <span className="shrink-0 font-mono text-[11px] text-ink/40">{step.duration_ms ?? 0}ms</span>
        </div>
        {step.detail && <p className="text-sm leading-6 text-ink/70">{step.detail}</p>}
        {entries.length > 0 && (
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {entries.map(([key, value]) => (
              <span key={key} className="rounded-full border border-line bg-paper px-2 py-0.5 font-mono text-[11px] text-ink/60">
                {key}: {formatValue(value)}
              </span>
            ))}
          </div>
        )}
      </div>
    </li>
  );
}

function formatValue(value: unknown): string {
  if (Array.isArray(value)) return value.join(", ") || "-";
  if (value && typeof value === "object") {
    return (
      Object.entries(value as Record<string, unknown>)
        .map(([key, item]) => `${key}=${item}`)
        .join(", ") || "-"
    );
  }
  return String(value);
}
