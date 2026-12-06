import {
  CheckCircle2,
  Circle,
  Loader2,
  AlertCircle,
  Wrench,
  Globe,
  Search,
  MessageSquareWarning,
  Share2,
  Briefcase,
} from "lucide-react";
import type { LiveToolItem, PipelineStageStatus } from "../types";

interface PipelineStepperProps {
  stages: PipelineStageStatus[];
  tools: LiveToolItem[];
  sourceMode: "live" | "cached" | null;
  compact?: boolean;
}

const TOOL_LABELS: Record<string, { label: string; Icon: typeof Globe }> = {
  whois_lookup: { label: "Domain Age Check", Icon: Globe },
  search_official_domain: { label: "Official Site Lookup", Icon: Search },
  search_company_reviews: { label: "Scam Reports Check", Icon: MessageSquareWarning },
  search_social_presence: { label: "Social Profiles Check", Icon: Share2 },
  company_hiring_snapshot: { label: "Live Job Board Check", Icon: Briefcase },
};

const FRIENDLY_STAGE_LABELS: Record<string, string> = {
  extract: "Extract Claims",
  redflag_scan: "Check Red Flags",
  agent_verify: "Verify Company",
  synthesize: "Score & Ground",
};

export function PipelineStepper({ stages, tools, sourceMode, compact = false }: PipelineStepperProps) {
  if (stages.every((s) => s.state === "idle")) {
    return null;
  }

  return (
    <section
      className={`card-surface rounded-2xl p-4 ${compact ? "mb-4" : "mb-5"} animate-enter`}
      aria-label="Verification pipeline progress"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="text-xs font-semibold uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
          {compact ? "Pipeline Steps & Checks" : "Checking Posting..."}
        </div>
        {sourceMode && (
          <span
            className="rounded-full px-2.5 py-0.5 text-[11px] font-medium font-mono-code"
            style={{
              backgroundColor: "var(--surface-subtle)",
              color: "var(--text-muted)",
              border: "1px solid var(--border)",
            }}
          >
            {sourceMode === "cached" ? "Cached snapshot" : "Live verification"}
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
        {stages.map((stage, idx) => {
          const isRunning = stage.state === "running";
          const isDone = stage.state === "done";
          const isError = stage.state === "error";
          const displayLabel = FRIENDLY_STAGE_LABELS[stage.key] ?? stage.label;

          return (
            <div
              key={stage.key}
              className={`rounded-xl p-3 min-w-0 transition-all ${isRunning ? "animate-pulse-soft" : ""}`}
              style={{
                backgroundColor: isRunning ? "var(--accent-soft)" : "var(--surface-subtle)",
                border: `1px solid ${isRunning ? "var(--accent)" : "var(--border)"}`,
              }}
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <span className="text-[10px] font-mono-code font-medium" style={{ color: "var(--text-muted)" }}>
                  CHECK {idx + 1}
                </span>
                {isRunning && <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" style={{ color: "var(--accent)" }} />}
                {isDone && <CheckCircle2 className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--risk-low)" }} />}
                {isError && <AlertCircle className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--risk-high)" }} />}
                {stage.state === "idle" && <Circle className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--text-muted)" }} />}
              </div>
              <div className="text-xs font-semibold truncate">{displayLabel}</div>
              <div className="mt-1 text-[11px] truncate" style={{ color: "var(--text-muted)" }}>
                {stage.detail || (stage.elapsed_ms != null ? `${stage.elapsed_ms} ms` : "Waiting")}
              </div>
            </div>
          );
        })}
      </div>

      {tools.length > 0 && (
        <div className="mt-3 pt-3 flex flex-wrap items-center gap-2 min-w-0" style={{ borderTop: "1px solid var(--border)" }}>
          <span className="inline-flex items-center gap-1 text-[11px] font-medium shrink-0" style={{ color: "var(--text-muted)" }}>
            <Wrench className="h-3 w-3" />
            Checks run:
          </span>
          {tools.map((t, i) => {
            const meta = TOOL_LABELS[t.tool];
            const ToolIcon = meta?.Icon ?? Wrench;
            const label = meta?.label ?? t.tool;
            const dotColor =
              t.status === "warn"
                ? "var(--risk-medium)"
                : t.status === "muted"
                ? "var(--text-muted)"
                : "var(--risk-low)";

            return (
              <span
                key={`${t.tool}-${i}`}
                title={`${label}: ${t.summary}`}
                className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] max-w-full min-w-0 overflow-hidden animate-enter"
                style={{
                  backgroundColor: "var(--surface-subtle)",
                  border: "1px solid var(--border)",
                  color: "var(--text)",
                }}
              >
                <span className="h-1.5 w-1.5 rounded-full shrink-0" style={{ backgroundColor: dotColor }} />
                <ToolIcon className="h-3 w-3 shrink-0" style={{ color: "var(--text-muted)" }} />
                <span className="font-semibold shrink-0">{label}</span>
                <span className="truncate min-w-0" style={{ color: "var(--text-muted)" }}>
                  · {t.summary}
                </span>
                {t.elapsed_ms > 0 && (
                  <span className="font-mono-code text-[10px] shrink-0" style={{ color: "var(--text-muted)" }}>
                    ({t.elapsed_ms}ms)
                  </span>
                )}
              </span>
            );
          })}
        </div>
      )}
    </section>
  );
}
