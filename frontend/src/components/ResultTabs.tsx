import {
  ShieldAlert,
  ShieldCheck,
  Shield,
  Lock,
  CheckCircle2,
  ListChecks,
  Building2,
  Wrench,
  Globe,
  Flag,
  MessageSquare,
} from "lucide-react";
import type { AnalysisResult, LiveToolItem, PipelineStageStatus, ScoreBreakdownItem } from "../types";
import { EvidenceCard } from "./EvidenceCard";
import { RoleCompanySnapshot } from "./RoleCompanySnapshot";
import { ExtractedClaims } from "./ExtractedClaims";
import { PipelineStepper } from "./PipelineStepper";
import { AgentWorkbench } from "./AgentWorkbench";

export type ResultTabKey = "why" | "company" | "score" | "trace";

interface ResultTabsProps {
  result: AnalysisResult;
  postingText: string;
  activeTab: ResultTabKey;
  onChangeTab: (tab: ResultTabKey) => void;
  stages: PipelineStageStatus[];
  tools: LiveToolItem[];
  sourceMode: "live" | "cached" | null;
}

function getCategoryMeta(category: ScoreBreakdownItem["category"]) {
  if (category === "domain") {
    return { label: "Domain", Icon: Globe };
  }
  if (category === "channel") {
    return { label: "Channel", Icon: MessageSquare };
  }
  return { label: "Pattern", Icon: Flag };
}

function getScoreColor(label: AnalysisResult["verdict"]["risk_label"]) {
  if (label === "high") return { color: "var(--risk-high)", bg: "var(--risk-high-bg)" };
  if (label === "medium") return { color: "var(--risk-medium)", bg: "var(--risk-medium-bg)" };
  return { color: "var(--risk-low)", bg: "var(--risk-low-bg)" };
}

export function ResultTabs({
  result,
  postingText,
  activeTab,
  onChangeTab,
  stages,
  tools,
  sourceMode,
}: ResultTabsProps) {
  const { verdict, score_breakdown, extracted, company_snapshot: snap, agent_findings, domain_similarity: sim } = result;
  const rawSum = score_breakdown.reduce((acc, item) => acc + item.points, 0);
  const isCapped = rawSum > 100;
  const tokens = getScoreColor(verdict.risk_label);
  const isVerifiedBadge = Boolean(sim?.exact_match || snap?.website_meta?.reachable);

  const tabs: Array<{
    key: ResultTabKey;
    label: string;
    Icon: typeof ListChecks;
    badge: string;
  }> = [
    {
      key: "why",
      label: "Why This Verdict",
      Icon: ListChecks,
      badge: String(verdict.evidence.length),
    },
    {
      key: "company",
      label: "Company & Role",
      Icon: Building2,
      badge: snap?.open_roles_count != null ? `${snap.open_roles_count} roles` : isVerifiedBadge ? "Verified" : "Check",
    },
    {
      key: "score",
      label: "Score Breakdown",
      Icon: Lock,
      badge: `${verdict.risk_score}/100`,
    },
    {
      key: "trace",
      label: "Details & Trace",
      Icon: Wrench,
      badge: String(agent_findings.length),
    },
  ];

  return (
    <section aria-label="Detailed analysis workspace" className="mb-5">
      {/* 2x2 grid on mobile, 4 columns on sm+ so labels never truncate awkwardly */}
      <div
        role="tablist"
        aria-label="Result sections"
        className="card-surface rounded-2xl p-1.5 mb-4 grid grid-cols-2 sm:grid-cols-4 gap-1.5"
      >
        {tabs.map(({ key, label, Icon, badge }) => {
          const active = activeTab === key;
          return (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChangeTab(key)}
              className="rounded-xl px-3 py-2 flex items-center justify-between gap-2 text-left transition-all cursor-pointer min-w-0"
              style={{
                backgroundColor: active ? "var(--accent-soft)" : "transparent",
                color: active ? "var(--accent)" : "var(--text-muted)",
                border: `1px solid ${active ? "var(--accent)" : "transparent"}`,
              }}
            >
              <span className="inline-flex items-center gap-1.5 min-w-0">
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="text-xs font-semibold truncate">{label}</span>
              </span>
              <span
                className="shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-mono-code font-medium"
                style={{
                  backgroundColor: active ? "var(--surface)" : "var(--surface-subtle)",
                  color: active ? "var(--accent)" : "var(--text-muted)",
                  border: "1px solid var(--border)",
                }}
              >
                {badge}
              </span>
            </button>
          );
        })}
      </div>

      {/* Tab Panel Content */}
      {activeTab === "why" && (
        <div key="why" role="tabpanel" className="animate-tab">
          <EvidenceCard evidence={verdict.evidence} redFlagPhrases={extracted.red_flag_phrases} />
        </div>
      )}

      {activeTab === "company" && (
        <div key="company" role="tabpanel" className="animate-tab">
          <RoleCompanySnapshot result={result} />
        </div>
      )}

      {activeTab === "score" && (
        <div key="score" role="tabpanel" className="animate-tab">
          <section className="card-surface rounded-2xl p-5 mb-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <h2 className="text-sm font-bold flex items-center gap-2">
                  {verdict.risk_label === "high" ? (
                    <ShieldAlert className="h-4 w-4" style={{ color: tokens.color }} />
                  ) : verdict.risk_label === "medium" ? (
                    <Shield className="h-4 w-4" style={{ color: tokens.color }} />
                  ) : (
                    <ShieldCheck className="h-4 w-4" style={{ color: tokens.color }} />
                  )}
                  Deterministic Score Ledger
                </h2>
                <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
                  Every point below comes strictly from audited Python rules — the LLM never picks or edits the score.
                </p>
              </div>
              <span
                className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold"
                style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
              >
                <Lock className="h-3 w-3" />
                100% Code-Scored
              </span>
            </div>

            {score_breakdown.length === 0 ? (
              <div className="subtle-surface rounded-xl p-4 text-xs leading-relaxed flex items-start gap-2.5" style={{ color: "var(--text-muted)" }}>
                <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" style={{ color: "var(--risk-low)" }} />
                <div>
                  <div className="font-semibold mb-0.5" style={{ color: "var(--risk-low)" }}>
                    +0 risk points triggered
                  </div>
                  No unregistered or newly registered domain, typosquat mismatch, suspicious phrase, or scam-pattern rules fired.
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {score_breakdown.map((item) => {
                  const cat = getCategoryMeta(item.category);
                  const CatIcon = cat.Icon;
                  const pct = Math.max(8, Math.min(100, Math.round((item.points / 40) * 100)));

                  return (
                    <div key={item.id} className="subtle-surface rounded-xl p-3">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span
                              className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium"
                              style={{
                                backgroundColor: "var(--surface)",
                                color: "var(--text-muted)",
                                border: "1px solid var(--border)",
                              }}
                            >
                              <CatIcon className="h-2.5 w-2.5" />
                              {cat.label}
                            </span>
                            <span className="text-xs font-semibold">{item.label}</span>
                          </div>
                          <p className="text-xs leading-snug mt-1" style={{ color: "var(--text-muted)" }}>
                            {item.detail}
                          </p>
                        </div>
                        <span
                          className="shrink-0 rounded-md px-2 py-0.5 text-xs font-bold font-mono-code"
                          style={{ backgroundColor: tokens.bg, color: tokens.color }}
                        >
                          +{item.points}
                        </span>
                      </div>

                      <div
                        className="mt-2 h-1.5 w-full rounded-full overflow-hidden"
                        style={{ backgroundColor: "var(--surface)" }}
                      >
                        <div
                          className="h-full rounded-full animate-bar"
                          style={{ width: `${pct}%`, backgroundColor: tokens.color }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            <div
              className="mt-4 pt-3 flex flex-wrap items-center justify-between gap-2 text-xs font-mono-code"
              style={{ borderTop: "1px solid var(--border)", color: "var(--text-muted)" }}
            >
              <span>
                Thresholds: 0–29 Low · 30–60 Medium · 61–100 High
              </span>
              <span className="font-semibold" style={{ color: "var(--text)" }}>
                Rule total{isCapped ? ` (raw ${rawSum}, capped at 100)` : ""}: {verdict.risk_score} / 100
              </span>
            </div>
          </section>
        </div>
      )}

      {activeTab === "trace" && (
        <div key="trace" role="tabpanel" className="animate-tab">
          <ExtractedClaims extracted={extracted} />
          <PipelineStepper stages={stages} tools={tools} sourceMode={sourceMode} compact />
          <AgentWorkbench result={result} postingText={postingText} />
        </div>
      )}
    </section>
  );
}
