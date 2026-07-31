import { AlertTriangle, CheckCircle2, HelpCircle, ShieldCheck } from "lucide-react";
import type { Authority, Decision, SyncStatus } from "../types";

export const decisionClass: Record<Decision, string> = {
  ANSWER: "border-verified/30 bg-verified/10 text-verified",
  CLARIFY: "border-blurple/30 bg-blurple/10 text-blurple",
  ABSTAIN: "border-amber/35 bg-amber/10 text-amber",
};

const syncClass: Record<SyncStatus, string> = {
  fresh: "border-verified/30 bg-verified/10 text-verified",
  stale: "border-amber/35 bg-amber/10 text-amber",
  syncing: "border-blurple/30 bg-blurple/10 text-blurple",
  failed: "border-red-400/35 bg-red-50 text-red-700",
  not_configured: "border-ink/15 bg-ink/5 text-ink/60",
};

export function DecisionBadge({ decision }: { decision: Decision }) {
  const Icon = decision === "ANSWER" ? CheckCircle2 : decision === "CLARIFY" ? HelpCircle : AlertTriangle;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-xs ${decisionClass[decision]}`}>
      <Icon size={14} />
      {decision}
    </span>
  );
}

export function AuthorityBadge({ authority }: { authority: Authority }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs ${
        authority === "official"
          ? "border-verified/30 bg-verified/10 text-verified"
          : "border-blurple/25 bg-blurple/10 text-blurple"
      }`}
    >
      {authority === "official" && <ShieldCheck size={13} />}
      {authority}
    </span>
  );
}

export function SyncBadge({ status }: { status: SyncStatus }) {
  return <span className={`rounded-full border px-2.5 py-1 font-mono text-xs ${syncClass[status]}`}>{status}</span>;
}
