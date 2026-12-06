import { Building2, Globe, Mail, DollarSign, Laptop, MessageSquare, Flag } from "lucide-react";
import type { ExtractedPosting } from "../types";

interface ExtractedClaimsProps {
  extracted: ExtractedPosting;
}

export function ExtractedClaims({ extracted }: ExtractedClaimsProps) {
  const claimItems = [
    { icon: Building2, label: "Company", value: extracted.company_name || "Not stated" },
    {
      icon: Globe,
      label: "Claimed Domain",
      value: extracted.claimed_email_domain || extracted.claimed_domain || "None stated",
    },
    { icon: Mail, label: "Contact Email", value: extracted.claimed_email || "None stated" },
    { icon: DollarSign, label: "Compensation", value: extracted.salary_range || "Not stated" },
    { icon: Laptop, label: "Work Mode", value: extracted.remote_flag ? "Remote claimed" : "On-site / Unspecified" },
    { icon: MessageSquare, label: "Channel", value: extracted.contact_channel || "Standard / Unspecified" },
  ];

  const activeFlags = [
    extracted.risk_flags?.has_fake_check_or_reshipping && "Fake check / reshipping",
    extracted.risk_flags?.has_upfront_payment && "Upfront payment",
    extracted.risk_flags?.has_no_interview_pressure && "No-interview pressure",
    extracted.risk_flags?.has_unrealistic_pay && "Unrealistic pay",
  ].filter(Boolean) as string[];

  return (
    <section className="card-surface rounded-2xl p-5 mb-5 animate-enter">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h2 className="text-sm font-bold">Extracted Claims</h2>
        {activeFlags.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {activeFlags.map((flag) => (
              <span
                key={flag}
                className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium"
                style={{ backgroundColor: "var(--risk-high-bg)", color: "var(--risk-high)" }}
              >
                <Flag className="h-3 w-3" />
                {flag}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
        {claimItems.map((item) => {
          const Icon = item.icon;
          const isMissing = item.value.startsWith("None") || item.value === "Not stated";
          return (
            <div key={item.label} className="subtle-surface rounded-xl p-2.5">
              <div className="flex items-center gap-1.5 text-[11px] mb-1" style={{ color: "var(--text-muted)" }}>
                <Icon className="h-3 w-3 shrink-0" />
                {item.label}
              </div>
              <div
                className="text-xs font-medium font-mono-code truncate"
                title={item.value}
                style={{ color: isMissing ? "var(--text-muted)" : "var(--text)" }}
              >
                {item.value}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
