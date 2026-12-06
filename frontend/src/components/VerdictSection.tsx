import { useState } from "react";
import { ShieldAlert, ShieldCheck, Shield, Lock, Copy, Check } from "lucide-react";
import type { AnalysisResult, RiskLabel, ScoreBreakdownItem } from "../types";

interface VerdictSectionProps {
  result: AnalysisResult;
}

function getRiskTokens(label: RiskLabel) {
  if (label === "high") {
    return {
      color: "var(--risk-high)",
      bg: "var(--risk-high-bg)",
      title: "HIGH RISK",
      Icon: ShieldAlert,
    };
  }
  if (label === "medium") {
    return {
      color: "var(--risk-medium)",
      bg: "var(--risk-medium-bg)",
      title: "MEDIUM RISK",
      Icon: Shield,
    };
  }
  return {
    color: "var(--risk-low)",
    bg: "var(--risk-low-bg)",
    title: "LOW RISK",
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

  // Polar tick helper for exact 30 and 60 boundaries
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
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 220 128" className="w-56 overflow-visible" aria-label={`Risk score ${clamped} out of 100`}>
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
      <div className="flex items-center justify-between w-52 text-[11px] font-mono-code mt-1" style={{ color: "var(--text-muted)" }}>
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

export function VerdictSection({ result }: VerdictSectionProps) {
  const [copied, setCopied] = useState(false);
  const { verdict, score_breakdown } = result;
  const tokens = getRiskTokens(verdict.risk_label);
  const { Icon } = tokens;

  const rawSum = score_breakdown.reduce((acc, item) => acc + item.points, 0);
  const isCapped = rawSum > 100;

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
    <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 mb-5 animate-enter">
      <div className="card-surface rounded-2xl p-5 lg:col-span-7 flex flex-col justify-between">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <span
              className="inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-bold tracking-wide"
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

          <div className="flex flex-col sm:flex-row items-center gap-6">
            <RiskGauge score={verdict.risk_score} color={tokens.color} />
            <div className="flex-1">
              <p className="text-sm leading-relaxed" style={{ color: "var(--text)" }}>
                {verdict.explanation}
              </p>
            </div>
          </div>
        </div>

        <p className="mt-4 pt-3 text-xs" style={{ color: "var(--text-muted)", borderTop: "1px solid var(--border)" }}>
          Risk signal, not a legal verdict — highlights verifiable anomalies worth checking before sharing documents or money.
        </p>
      </div>

      <div className="card-surface rounded-2xl p-5 lg:col-span-5 flex flex-col">
        <div className="flex items-center justify-between gap-2 mb-3">
          <h2 className="text-sm font-bold">Deterministic Score Ledger</h2>
          <span
            className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium"
            style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
          >
            <Lock className="h-3 w-3" />
            Code-scored
          </span>
        </div>

        {score_breakdown.length === 0 ? (
          <div className="subtle-surface rounded-xl p-4 text-xs leading-relaxed my-auto" style={{ color: "var(--text-muted)" }}>
            <div className="font-semibold mb-1" style={{ color: "var(--risk-low)" }}>
              +0 points triggered
            </div>
            No unregistered/new domain, typosquat, suspicious phrase, or scam-pattern rules fired.
          </div>
        ) : (
          <div className="space-y-2 overflow-y-auto max-h-64 pr-1">
            {score_breakdown.map((item: ScoreBreakdownItem) => (
              <div
                key={item.id}
                className="subtle-surface rounded-xl p-2.5 flex items-start justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-xs font-semibold">{item.label}</div>
                  <div className="text-[11px] leading-snug mt-0.5" style={{ color: "var(--text-muted)" }}>
                    {item.detail}
                  </div>
                </div>
                <span
                  className="shrink-0 rounded-md px-2 py-0.5 text-xs font-bold font-mono-code"
                  style={{ backgroundColor: tokens.bg, color: tokens.color }}
                >
                  +{item.points}
                </span>
              </div>
            ))}
          </div>
        )}

        <div
          className="mt-auto pt-3 flex items-center justify-between text-xs font-mono-code"
          style={{ borderTop: "1px solid var(--border)", color: "var(--text-muted)" }}
        >
          <span>Rule total{isCapped ? ` (raw ${rawSum}, capped at 100)` : ""}</span>
          <span className="font-semibold" style={{ color: "var(--text)" }}>
            {verdict.risk_score} / 100
          </span>
        </div>
      </div>
    </section>
  );
}
