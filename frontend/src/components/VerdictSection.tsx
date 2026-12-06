import { useState } from "react";
import {
  ShieldAlert,
  ShieldCheck,
  Shield,
  Copy,
  Check,
  Globe,
  MessageSquare,
  Briefcase,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Flag,
} from "lucide-react";
import type { AnalysisResult, RiskLabel } from "../types";
import type { ResultTabKey } from "./ResultTabs";

interface VerdictSectionProps {
  result: AnalysisResult;
  onSelectTab?: (tab: ResultTabKey) => void;
}

function getRiskTokens(label: RiskLabel) {
  if (label === "high") {
    return {
      color: "var(--risk-high)",
      bg: "var(--risk-high-bg)",
      title: "HIGH RISK",
      actionTitle: "Do not pay, deposit checks, or share sensitive IDs",
      actionHint:
        "Independent scam signals fired. Only trust openings listed directly on the company's official careers domain.",
      ActionIcon: ShieldAlert,
      Icon: ShieldAlert,
    };
  }
  if (label === "medium") {
    return {
      color: "var(--risk-medium)",
      bg: "var(--risk-medium-bg)",
      title: "MEDIUM RISK",
      actionTitle: "Verify on the company's official careers page first",
      actionHint:
        "Unusual channel or missing official domain verification detected. Confirm the recruiter independently before proceeding.",
      ActionIcon: AlertTriangle,
      Icon: Shield,
    };
  }
  return {
    color: "var(--risk-low)",
    bg: "var(--risk-low-bg)",
    title: "LOW RISK",
    actionTitle: "No major scam patterns detected — apply via official site",
    actionHint:
      "Routine caution still applies: never send registration fees or personal banking/ID documents before a verified interview.",
    ActionIcon: CheckCircle2,
    Icon: ShieldCheck,
  };
}

function RiskGauge({ score, color }: { score: number; color: string }) {
  const clamped = Math.max(0, Math.min(100, score));
  const radius = 84;
  const cx = 110;
  const cy = 104;
  const arcLen = Math.PI * radius;
  const dashOffset = arcLen * (1 - clamped / 100);

  const tickCoords = (pct: number) => {
    const angle = Math.PI * (1 - pct / 100);
    const rInner = radius - 11;
    const rOuter = radius + 11;
    return {
      x1: cx + rInner * Math.cos(angle),
      y1: cy - rInner * Math.sin(angle),
      x2: cx + rOuter * Math.cos(angle),
      y2: cy - rOuter * Math.sin(angle),
      lx: cx + (radius + 22) * Math.cos(angle),
      ly: cy - (radius + 22) * Math.sin(angle),
    };
  };

  const t30 = tickCoords(30);
  const t60 = tickCoords(60);

  return (
    <div className="flex flex-col items-center shrink-0">
      <svg viewBox="0 0 220 128" className="w-52 sm:w-56 overflow-visible" aria-label={`Risk score ${clamped} out of 100`}>
        <path
          d={`M ${cx - radius} ${cy} A ${radius} ${radius} 0 0 1 ${cx + radius} ${cy}`}
          fill="none"
          stroke="var(--surface-subtle)"
          strokeWidth="16"
          strokeLinecap="round"
        />
        <path
          d={`M ${cx - radius} ${cy} A ${radius} ${radius} 0 0 1 ${cx + radius} ${cy}`}
          fill="none"
          stroke={color}
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={arcLen}
          strokeDashoffset={dashOffset}
          style={{ transition: "stroke-dashoffset 700ms cubic-bezier(0.22, 1, 0.36, 1), stroke 250ms ease" }}
        />
        {[t30, t60].map((t, idx) => (
          <g key={idx}>
            <line
              x1={t.x1}
              y1={t.y1}
              x2={t.x2}
              y2={t.y2}
              stroke="var(--text-muted)"
              strokeWidth="1.5"
              strokeOpacity="0.65"
            />
            <text
              x={t.lx}
              y={t.ly}
              textAnchor="middle"
              dominantBaseline="middle"
              fontSize="10"
              className="font-mono-code"
              fill="var(--text-muted)"
            >
              {idx === 0 ? "30" : "60"}
            </text>
          </g>
        ))}
        <text
          x={cx}
          y={cy - 18}
          textAnchor="middle"
          fontSize="34"
          fontWeight="700"
          className="font-display"
          fill="var(--text)"
        >
          {clamped}
        </text>
        <text
          x={cx}
          y={cy + 3}
          textAnchor="middle"
          fontSize="11"
          className="font-mono-code"
          fill="var(--text-muted)"
        >
          / 100 SCORE
        </text>
      </svg>
      <div className="flex items-center justify-between w-48 sm:w-52 text-[11px] font-mono-code mt-1" style={{ color: "var(--text-muted)" }}>
        <span>0–29 low</span>
        <span>30–60 med</span>
        <span>61–100 high</span>
      </div>
    </div>
  );
}

function buildMarkdownReport(result: AnalysisResult): string {
  const { verdict, score_breakdown, extracted } = result;
  const lines = [
    `# JobShield Verification Report`,
    `- **Company:** ${extracted.company_name || "Unknown"}`,
    `- **Verdict:** ${verdict.risk_score}/100 (${verdict.risk_label.toUpperCase()} RISK)`,
    ``,
    `## Deterministic Score Breakdown`,
    ...(score_breakdown.length > 0
      ? score_breakdown.map((b) => `- +${b.points} pts — **${b.label}**: ${b.detail}`)
      : [`- +0 pts — No deterministic risk rules triggered.`]),
    ``,
    `## Evidence`,
    ...verdict.evidence.map((e) => `- ${e}`),
    ``,
    `## Summary`,
    verdict.explanation,
  ];
  return lines.join("\n");
}

function getQuickSignals(result: AnalysisResult) {
  const { extracted, domain_similarity: sim, company_snapshot: snap, redflag_scan, agent_findings } = result;
  const whoisRaw = agent_findings.find((f) => f.tool === "whois_lookup")?.raw;

  // 1. Domain Trust
  let domainStatus = "Not claimed";
  let domainTone: "good" | "warn" | "bad" | "neutral" = "neutral";
  if (whoisRaw?.domain_not_registered) {
    domainStatus = "Unregistered domain";
    domainTone = "bad";
  } else if (sim?.typosquat_suspected) {
    domainStatus = "Lookalike mismatch";
    domainTone = "bad";
  } else if (whoisRaw?.newly_registered) {
    domainStatus = `New (${whoisRaw.age_days ?? "<180"}d)`;
    domainTone = "warn";
  } else if (sim?.exact_match || snap?.website_meta?.reachable) {
    const yrs =
      typeof whoisRaw?.age_days === "number" && whoisRaw.age_days >= 365
        ? ` · ${(whoisRaw.age_days / 365).toFixed(0)}y+`
        : "";
    domainStatus = `Official match${yrs}`;
    domainTone = "good";
  } else if (sim?.no_official_domain_found) {
    domainStatus = "Unverified domain";
    domainTone = "warn";
  }

  // 2. Scam Rules & Payment Checks
  const flags = extracted.risk_flags;
  const flagCount = [
    flags?.has_fake_check_or_reshipping,
    flags?.has_upfront_payment,
    flags?.has_no_interview_pressure,
    flags?.has_unrealistic_pay,
  ].filter(Boolean).length;
  const phraseCount = extracted.red_flag_phrases.length + (redflag_scan?.total_hits || 0);
  let patternStatus = "None detected";
  let patternTone: "good" | "warn" | "bad" | "neutral" = "good";
  if (flags?.has_fake_check_or_reshipping || flags?.has_upfront_payment || flagCount >= 2) {
    patternStatus = `${flagCount} critical flag${flagCount === 1 ? "" : "s"}`;
    patternTone = "bad";
  } else if (flagCount > 0 || phraseCount > 0) {
    patternStatus = `${flagCount + phraseCount} signal${flagCount + phraseCount === 1 ? "" : "s"} noted`;
    patternTone = "warn";
  }

  // 3. Contact Channel
  const rawChannel = (extracted.contact_channel || "").trim();
  const lowerChannel = rawChannel.toLowerCase();
  const isOffPlatform =
    lowerChannel.includes("whatsapp") || lowerChannel.includes("telegram") || lowerChannel.includes("text");
  const channelStatus = rawChannel || "Official / Unspecified";
  const channelTone: "good" | "warn" | "bad" | "neutral" = isOffPlatform
    ? "warn"
    : rawChannel
    ? "good"
    : "neutral";

  // 4. Live Hiring Activity
  let hiringStatus = "Unverified";
  let hiringTone: "good" | "warn" | "bad" | "neutral" = "neutral";
  if (snap?.actively_hiring) {
    hiringStatus =
      snap.open_roles_count != null ? `${snap.open_roles_count} live roles` : "Careers active";
    hiringTone = "good";
  } else if (domainTone === "bad") {
    hiringStatus = "No live board match";
    hiringTone = "warn";
  }

  const toneColors = (tone: "good" | "warn" | "bad" | "neutral") => {
    if (tone === "good") return { color: "var(--risk-low)", bg: "var(--risk-low-bg)" };
    if (tone === "warn") return { color: "var(--risk-medium)", bg: "var(--risk-medium-bg)" };
    if (tone === "bad") return { color: "var(--risk-high)", bg: "var(--risk-high-bg)" };
    return { color: "var(--text-muted)", bg: "var(--surface-subtle)" };
  };

  return [
    { label: "Domain Trust", value: domainStatus, Icon: Globe, tab: "company" as ResultTabKey, ...toneColors(domainTone) },
    { label: "Scam Signals", value: patternStatus, Icon: Flag, tab: "why" as ResultTabKey, ...toneColors(patternTone) },
    { label: "Contact Channel", value: channelStatus, Icon: MessageSquare, tab: "trace" as ResultTabKey, ...toneColors(channelTone) },
    { label: "Hiring Activity", value: hiringStatus, Icon: Briefcase, tab: "company" as ResultTabKey, ...toneColors(hiringTone) },
  ];
}

export function VerdictSection({ result, onSelectTab }: VerdictSectionProps) {
  const [copied, setCopied] = useState(false);
  const { verdict } = result;
  const tokens = getRiskTokens(verdict.risk_label);
  const { Icon, ActionIcon } = tokens;
  const quickSignals = getQuickSignals(result);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(buildMarkdownReport(result));
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failures in restricted contexts
    }
  };

  return (
    <section className="card-surface rounded-2xl p-5 mb-4 animate-enter" aria-label="Verification verdict summary">
      {/* Top Row: Risk badge + Copy Report */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <span
          className="inline-flex items-center gap-2 rounded-full px-3.5 py-1 text-xs font-bold tracking-wide"
          style={{ backgroundColor: tokens.bg, color: tokens.color }}
        >
          <Icon className="h-4 w-4" />
          {tokens.title}
        </span>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium cursor-pointer transition-opacity hover:opacity-80"
          style={{
            backgroundColor: "var(--surface-subtle)",
            color: "var(--text-muted)",
            border: "1px solid var(--border)",
          }}
        >
          {copied ? <Check className="h-3.5 w-3.5" style={{ color: "var(--risk-low)" }} /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? "Copied report" : "Copy report"}
        </button>
      </div>

      {/* Hero Row: Gauge + Recommended Action + Explanation */}
      <div className="flex flex-col md:flex-row items-center md:items-start gap-6">
        <RiskGauge score={verdict.risk_score} color={tokens.color} />

        <div className="flex-1 min-w-0 w-full">
          <div
            className="rounded-xl p-3.5 mb-3 flex items-start gap-2.5"
            style={{
              backgroundColor: tokens.bg,
              border: `1px solid ${tokens.color}`,
            }}
          >
            <ActionIcon className="h-4 w-4 shrink-0 mt-0.5" style={{ color: tokens.color }} />
            <div className="min-w-0">
              <div className="text-xs font-bold" style={{ color: tokens.color }}>
                Recommended action: {tokens.actionTitle}
              </div>
              <p className="text-xs leading-relaxed mt-0.5" style={{ color: "var(--text)" }}>
                {tokens.actionHint}
              </p>
            </div>
          </div>

          <p className="text-sm leading-relaxed" style={{ color: "var(--text)" }}>
            {verdict.explanation}
          </p>
        </div>
      </div>

      {/* 4-Signal Quick Strip */}
      <div className="mt-4 pt-4 grid grid-cols-2 lg:grid-cols-4 gap-2.5" style={{ borderTop: "1px solid var(--border)" }}>
        {quickSignals.map((sig) => {
          const SigIcon = sig.Icon;
          return (
            <button
              key={sig.label}
              type="button"
              onClick={() => onSelectTab?.(sig.tab)}
              className="subtle-surface rounded-xl p-2.5 text-left flex items-center justify-between gap-2 transition-all hover:opacity-85 cursor-pointer min-w-0"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 text-[11px]" style={{ color: "var(--text-muted)" }}>
                  <SigIcon className="h-3 w-3 shrink-0" style={{ color: sig.color }} />
                  <span className="truncate">{sig.label}</span>
                </div>
                <div className="text-xs font-semibold truncate mt-0.5" style={{ color: "var(--text)" }}>
                  {sig.value}
                </div>
              </div>
              <ArrowRight className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--text-muted)" }} />
            </button>
          );
        })}
      </div>
    </section>
  );
}
