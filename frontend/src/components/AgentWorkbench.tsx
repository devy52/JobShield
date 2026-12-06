import { useState } from "react";
import {
  Globe,
  GitCompare,
  FileWarning,
  MessageSquareWarning,
  Linkedin,
  Code2,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  BadgeCheck,
} from "lucide-react";
import type { AnalysisResult, ToolFinding } from "../types";

interface AgentWorkbenchProps {
  result: AnalysisResult;
  postingText: string;
}

function safeHref(url: unknown): string | null {
  if (typeof url !== "string") return null;
  if (url.startsWith("https://") || url.startsWith("http://")) return url;
  return null;
}

function stripMarkdownTokens(text: string): string {
  return text
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .trim();
}

export function AgentWorkbench({ result, postingText }: AgentWorkbenchProps) {
  const [showRawJson, setShowRawJson] = useState(false);
  const [showPostingText, setShowPostingText] = useState(false);

  const whoisFindings = result.agent_findings.filter((f) => f.tool === "whois_lookup");
  const officialSearchFindings = result.agent_findings.filter((f) => f.tool === "search_official_domain");
  const reviewFindings = result.agent_findings.filter((f) => f.tool === "search_company_reviews");
  const socialFindings = result.agent_findings.filter((f) => f.tool === "search_social_presence");
  const sim = result.domain_similarity;
  const redflag = result.redflag_scan;
  const confirmed = result.confirmed_profiles;

  const hasConfirmedProfiles =
    confirmed &&
    (confirmed.official_domains.length > 0 ||
      Object.values(confirmed.social_profiles || {}).some((urls) => urls.length > 0));

  return (
    <section className="card-surface rounded-2xl p-5 mb-6 animate-enter">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-sm font-bold">Inspect the Agent&apos;s Work</h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
            Every tool the verification agent called and confirmed company records, structured for inspection.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {postingText && (
            <button
              type="button"
              onClick={() => setShowPostingText((v) => !v)}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium cursor-pointer"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text-muted)",
                border: "1px solid var(--border)",
              }}
            >
              Analyzed Text
              {showPostingText ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowRawJson((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium cursor-pointer"
            style={{
              backgroundColor: showRawJson ? "var(--accent-soft)" : "var(--surface-subtle)",
              color: showRawJson ? "var(--accent)" : "var(--text-muted)",
              border: `1px solid ${showRawJson ? "var(--accent)" : "var(--border)"}`,
            }}
          >
            <Code2 className="h-3.5 w-3.5" />
            Raw JSON
          </button>
        </div>
      </div>

      {showPostingText && postingText && (
        <pre
          className="subtle-surface rounded-xl p-3.5 mb-4 text-xs font-mono-code whitespace-pre-wrap overflow-x-auto max-h-56"
          style={{ color: "var(--text)" }}
        >
          {postingText.trim()}
        </pre>
      )}

      {result.agent_notes && (
        <div className="subtle-surface rounded-xl p-3.5 mb-4 text-xs leading-relaxed whitespace-pre-line">
          <span className="font-semibold mr-1.5" style={{ color: "var(--accent)" }}>
            Agent Summary:
          </span>
          <span style={{ color: "var(--text)" }}>{stripMarkdownTokens(result.agent_notes)}</span>
        </div>
      )}

      {confirmed?.confirmation_used && (
        <div className="subtle-surface rounded-xl p-3.5 mb-4">
          <div className="flex items-center gap-2 text-xs font-bold mb-2">
            <BadgeCheck className="h-4 w-4" style={{ color: "var(--risk-low)" }} />
            User-Confirmed Company Profiles
          </div>
          {!hasConfirmedProfiles ? (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              No official domains or social profiles were confirmed by the user; unconfirmed web results were excluded.
            </p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {confirmed.official_domains.map((dom) => (
                <a
                  key={`dom-${dom}`}
                  href={`https://${dom}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-mono-code hover:underline"
                  style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)", color: "var(--accent)" }}
                >
                  website: {dom}
                  <ExternalLink className="h-3 w-3" />
                </a>
              ))}
              {Object.entries(confirmed.social_profiles || {}).flatMap(([plat, urls]) =>
                urls.map((url) => {
                  const href = safeHref(url);
                  return href ? (
                    <a
                      key={`${plat}-${url}`}
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-mono-code hover:underline"
                      style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)", color: "var(--accent)" }}
                    >
                      {plat}: {url.replace(/^https?:\/\/(www\.)?/, "")}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : null;
                })
              )}
            </div>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        {/* WHOIS Card */}
        <div className="subtle-surface rounded-xl p-3.5">
          <div className="flex items-center gap-2 text-xs font-bold mb-2.5">
            <Globe className="h-4 w-4" style={{ color: "var(--accent)" }} />
            WHOIS Domain Registration
          </div>
          {whoisFindings.length === 0 ? (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              No domain was claimed in the posting, so WHOIS was not invoked.
            </p>
          ) : (
            <div className="space-y-2">
              {whoisFindings.map((f: ToolFinding, i: number) => {
                const raw = f.raw;
                const domain = String(raw.domain || "unknown");
                const notReg = Boolean(raw.domain_not_registered);
                const newlyReg = Boolean(raw.newly_registered);
                const failed = Boolean(raw.lookup_failed);
                let badgeLabel = "Established";
                let badgeColor = "var(--risk-low)";
                let badgeBg = "var(--risk-low-bg)";
                if (notReg) {
                  badgeLabel = "Unregistered";
                  badgeColor = "var(--risk-high)";
                  badgeBg = "var(--risk-high-bg)";
                } else if (newlyReg) {
                  badgeLabel = "Newly Registered";
                  badgeColor = "var(--risk-medium)";
                  badgeBg = "var(--risk-medium-bg)";
                } else if (failed) {
                  badgeLabel = "Lookup Failed";
                  badgeColor = "var(--text-muted)";
                  badgeBg = "var(--surface)";
                }

                return (
                  <div
                    key={`${domain}-${i}`}
                    className="rounded-lg p-2.5 text-xs"
                    style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="font-mono-code font-semibold">{domain}</span>
                      <span
                        className="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                        style={{ backgroundColor: badgeBg, color: badgeColor }}
                      >
                        {badgeLabel}
                      </span>
                    </div>
                    <div className="text-[11px] font-mono-code space-y-0.5" style={{ color: "var(--text-muted)" }}>
                      {raw.age_days != null && <div>Age: {String(raw.age_days)} days</div>}
                      {Boolean(raw.registrar) && <div>Registrar: {String(raw.registrar)}</div>}
                      {Boolean(raw.creation_date) && <div>Created: {String(raw.creation_date).slice(0, 10)}</div>}
                      {Boolean(raw.error) && <div className="truncate">Note: {String(raw.error)}</div>}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Domain Similarity & Official Domain Card */}
        <div className="subtle-surface rounded-xl p-3.5">
          <div className="flex items-center gap-2 text-xs font-bold mb-2.5">
            <GitCompare className="h-4 w-4" style={{ color: "var(--accent)" }} />
            Official Domain &amp; Typosquat Check
          </div>
          {sim ? (
            <div
              className="rounded-lg p-2.5 text-xs space-y-2"
              style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono-code">
                  {sim.claimed_domain} vs {sim.best_match || "no match"}
                </span>
                <span
                  className="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                  style={{
                    backgroundColor: sim.typosquat_suspected
                      ? "var(--risk-high-bg)"
                      : sim.exact_match
                      ? "var(--risk-low-bg)"
                      : "var(--risk-medium-bg)",
                    color: sim.typosquat_suspected
                      ? "var(--risk-high)"
                      : sim.exact_match
                      ? "var(--risk-low)"
                      : "var(--risk-medium)",
                  }}
                >
                  {sim.typosquat_suspected
                    ? "Typosquat Suspected"
                    : sim.exact_match
                    ? "Exact Match"
                    : "Unverified Domain"}
                </span>
              </div>
              <div className="text-[11px] font-mono-code flex gap-4" style={{ color: "var(--text-muted)" }}>
                <span>Domain ratio: {Math.round(sim.similarity_ratio * 100)}%</span>
                <span>Brand label: {Math.round(sim.core_label_ratio * 100)}%</span>
              </div>
            </div>
          ) : (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              No claimed domain to compare against confirmed official domains.
            </p>
          )}

          {officialSearchFindings.length > 0 && (
            <div className="mt-2.5">
              <div className="text-[11px] mb-1.5" style={{ color: "var(--text-muted)" }}>
                Official search candidates:
              </div>
              <div className="flex flex-wrap gap-1.5">
                {((officialSearchFindings[0].raw.candidate_domains as string[]) || []).slice(0, 6).map((dom) => (
                  <span
                    key={dom}
                    className="rounded-md px-2 py-0.5 text-[11px] font-mono-code"
                    style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
                  >
                    {dom}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Red-Flag Pattern Scan Card */}
        <div className="subtle-surface rounded-xl p-3.5">
          <div className="flex items-center gap-2 text-xs font-bold mb-2.5">
            <FileWarning className="h-4 w-4" style={{ color: "var(--accent)" }} />
            Deterministic Pattern Scan ({redflag.total_hits} hits)
          </div>
          {redflag.total_hits === 0 ? (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              0 exact keyword rules triggered in offline phrase scan.
            </p>
          ) : (
            <div className="space-y-1.5">
              {Object.entries(redflag.matches || {}).map(([cat, phrases]) => (
                <div
                  key={cat}
                  className="rounded-lg p-2 text-xs"
                  style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
                >
                  <div className="font-semibold font-mono-code text-[11px] mb-1">{cat}</div>
                  <div className="flex flex-wrap gap-1">
                    {phrases.map((p) => (
                      <span
                        key={p}
                        className="rounded px-1.5 py-0.5 text-[11px] font-mono-code"
                        style={{ backgroundColor: "var(--risk-high-bg)", color: "var(--risk-high)" }}
                      >
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Reviews & LinkedIn Card */}
        <div className="subtle-surface rounded-xl p-3.5">
          <div className="flex items-center gap-2 text-xs font-bold mb-2.5">
            <MessageSquareWarning className="h-4 w-4" style={{ color: "var(--accent)" }} />
            Web Complaints &amp; LinkedIn Presence
          </div>

          {socialFindings.length > 0 && (
            <div
              className="rounded-lg p-2.5 text-xs mb-2.5 flex items-center justify-between gap-2"
              style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
            >
              <span className="inline-flex items-center gap-1.5 font-medium">
                <Linkedin className="h-3.5 w-3.5" style={{ color: "var(--accent)" }} />
                {socialFindings[0].raw.linkedin_present
                  ? "LinkedIn page surfaced (shallow presence)"
                  : "No LinkedIn page surfaced"}
              </span>
              {safeHref((socialFindings[0].raw.linkedin_urls as string[] | undefined)?.[0]) && (
                <a
                  href={safeHref((socialFindings[0].raw.linkedin_urls as string[])[0])!}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] hover:underline"
                  style={{ color: "var(--accent)" }}
                >
                  View <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          )}

          {reviewFindings.length === 0 ? (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              No web complaint search ran for this posting.
            </p>
          ) : (
            <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
              {((reviewFindings[0].raw.results as Array<Record<string, unknown>>) || []).slice(0, 3).map((item, idx) => {
                const href = safeHref(item.url);
                return (
                  <div
                    key={idx}
                    className="rounded-lg p-2 text-xs"
                    style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
                  >
                    {href ? (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="font-medium hover:underline inline-flex items-center gap-1"
                        style={{ color: "var(--accent)" }}
                      >
                        <span className="line-clamp-1">{String(item.title || href)}</span>
                        <ExternalLink className="h-3 w-3 shrink-0" />
                      </a>
                    ) : (
                      <div className="font-medium">{String(item.title || "Search snippet")}</div>
                    )}
                    {Boolean(item.snippet) && (
                      <p className="text-[11px] line-clamp-2 mt-0.5" style={{ color: "var(--text-muted)" }}>
                        {String(item.snippet)}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {showRawJson && (
        <pre
          className="subtle-surface rounded-xl p-4 mt-4 text-[11px] font-mono-code overflow-x-auto max-h-96"
          style={{ color: "var(--text)" }}
        >
          {JSON.stringify(result, null, 2)}
        </pre>
      )}
    </section>
  );
}
