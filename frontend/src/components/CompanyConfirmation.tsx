import { useState } from "react";
import { CheckSquare, Square, ExternalLink, ShieldQuestion, ArrowRight, SkipForward, Plus } from "lucide-react";
import type { DiscoverCandidateItem, DiscoverResponse } from "../types";

interface CompanyConfirmationProps {
  discovery: DiscoverResponse;
  onConfirm: (confirmedDomains: string[], confirmedSocials: Record<string, string[]>) => void;
  onSkip: () => void;
}

function safeHref(url: string): string | null {
  if (url.startsWith("https://") || url.startsWith("http://")) return url;
  return null;
}

function normalizeCustomDomain(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .replace(/^https?:\/\//, "")
    .replace(/^www\./, "")
    .split("/")[0];
}

export function CompanyConfirmation({ discovery, onConfirm, onSkip }: CompanyConfirmationProps) {
  const [selectedDomains, setSelectedDomains] = useState<string[]>(() =>
    discovery.candidates.official_sites
      .filter((item) => item.pre_confirmed && item.domain)
      .map((item) => item.domain!)
  );
  const [customDomains, setCustomDomains] = useState<DiscoverCandidateItem[]>([]);

  const [selectedSocials, setSelectedSocials] = useState<Record<string, string[]>>(() => ({
    linkedin: discovery.candidates.linkedin.filter((i) => i.pre_confirmed).map((i) => i.url),
    instagram: discovery.candidates.instagram.filter((i) => i.pre_confirmed).map((i) => i.url),
    twitter: discovery.candidates.twitter.filter((i) => i.pre_confirmed).map((i) => i.url),
  }));

  const [customDomain, setCustomDomain] = useState("");

  const toggleDomain = (dom: string) => {
    setSelectedDomains((prev) => (prev.includes(dom) ? prev.filter((d) => d !== dom) : [...prev, dom]));
  };

  const toggleSocial = (platform: string, url: string) => {
    setSelectedSocials((prev) => {
      const curr = prev[platform] || [];
      return {
        ...prev,
        [platform]: curr.includes(url) ? curr.filter((u) => u !== url) : [...curr, url],
      };
    });
  };

  const addCustomDomain = () => {
    const clean = normalizeCustomDomain(customDomain);
    if (!clean) return;
    const alreadyInList =
      discovery.candidates.official_sites.some((i) => i.domain === clean) ||
      customDomains.some((i) => i.domain === clean);
    if (!alreadyInList) {
      setCustomDomains((prev) => [
        ...prev,
        {
          domain: clean,
          url: `https://${clean}`,
          title: clean,
          snippet: "Added manually by user",
          source: "user",
          pre_confirmed: true,
        },
      ]);
    }
    if (!selectedDomains.includes(clean)) {
      setSelectedDomains((prev) => [...prev, clean]);
    }
    setCustomDomain("");
  };

  const renderGroup = (
    title: string,
    items: DiscoverCandidateItem[],
    isDomainGroup: boolean,
    platformKey?: string
  ) => {
    if (items.length === 0 && !isDomainGroup) {
      return (
        <div className="subtle-surface rounded-xl p-3">
          <div className="text-xs font-bold mb-1">{title}</div>
          <p className="text-[11px]" style={{ color: "var(--text-muted)" }}>
            No candidates found on web search.
          </p>
        </div>
      );
    }

    return (
      <div className="subtle-surface rounded-xl p-3">
        <div className="text-xs font-bold mb-2">{title}</div>
        {items.length === 0 ? (
          <p className="text-[11px] mb-2" style={{ color: "var(--text-muted)" }}>
            No candidates found on web search.
          </p>
        ) : (
          <div className="space-y-2">
            {items.map((item, idx) => {
              const keyVal = isDomainGroup ? item.domain || item.url : item.url;
              const checked = isDomainGroup
                ? selectedDomains.includes(keyVal)
                : (selectedSocials[platformKey!] || []).includes(keyVal);
              const href = safeHref(item.url);

              return (
                <div
                  key={`${keyVal}-${idx}`}
                  onClick={() =>
                    isDomainGroup ? toggleDomain(keyVal) : toggleSocial(platformKey!, keyVal)
                  }
                  role="checkbox"
                  aria-checked={checked}
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === " " || e.key === "Enter") {
                      e.preventDefault();
                      isDomainGroup ? toggleDomain(keyVal) : toggleSocial(platformKey!, keyVal);
                    }
                  }}
                  className="rounded-lg p-2.5 text-xs cursor-pointer transition-colors flex items-start gap-2.5"
                  style={{
                    backgroundColor: checked ? "var(--accent-soft)" : "var(--surface)",
                    border: `1px solid ${checked ? "var(--accent)" : "var(--border)"}`,
                  }}
                >
                  {checked ? (
                    <CheckSquare className="h-4 w-4 shrink-0 mt-0.5" style={{ color: "var(--accent)" }} />
                  ) : (
                    <Square className="h-4 w-4 shrink-0 mt-0.5" style={{ color: "var(--text-muted)" }} />
                  )}

                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="font-semibold font-mono-code truncate">
                        {isDomainGroup ? item.domain : item.title}
                      </span>
                      <span
                        className="rounded-full px-2 py-0.5 text-[10px] font-medium"
                        style={{
                          backgroundColor: item.source === "user" ? "var(--risk-low-bg)" : "var(--surface-subtle)",
                          color: item.source === "user" ? "var(--risk-low)" : "var(--text-muted)",
                        }}
                      >
                        {item.source === "user" ? "User provided" : "Web match"}
                      </span>
                    </div>
                    <div className="text-[11px] truncate mt-0.5 font-mono-code" style={{ color: "var(--text-muted)" }}>
                      {item.url}
                    </div>
                    {item.snippet && (
                      <p className="text-[11px] line-clamp-2 mt-1" style={{ color: "var(--text-muted)" }}>
                        {item.snippet}
                      </p>
                    )}
                  </div>

                  {href && (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      aria-label={`Open ${item.url} in new tab`}
                      className="p-1 rounded hover:opacity-75 shrink-0"
                      style={{ color: "var(--accent)" }}
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {isDomainGroup && (
          <div className="mt-2.5 flex items-center gap-1.5">
            <input
              type="text"
              value={customDomain}
              onChange={(e) => setCustomDomain(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addCustomDomain();
                }
              }}
              placeholder="Add another official domain (e.g. careers.acme.com)"
              className="flex-1 rounded-lg px-2.5 py-1.5 text-[11px] font-mono-code outline-none"
              style={{
                backgroundColor: "var(--surface)",
                color: "var(--text)",
                border: "1px solid var(--border)",
              }}
            />
            <button
              type="button"
              onClick={addCustomDomain}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] font-medium cursor-pointer"
              style={{
                backgroundColor: "var(--surface)",
                color: "var(--text)",
                border: "1px solid var(--border)",
              }}
            >
              <Plus className="h-3 w-3" /> Add
            </button>
          </div>
        )}
      </div>
    );
  };

  return (
    <section className="card-surface rounded-2xl p-5 mb-5 animate-enter" aria-label="Confirm company identity">
      <div className="flex items-start gap-3 mb-4">
        <div
          className="flex h-9 w-9 items-center justify-center rounded-xl shrink-0"
          style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
        >
          <ShieldQuestion className="h-5 w-5" />
        </div>
        <div>
          <h2 className="text-sm font-bold">
            Confirm Company Identity{discovery.company_name ? ` — ${discovery.company_name}` : ""}
          </h2>
          <p className="text-xs mt-0.5 leading-relaxed" style={{ color: "var(--text-muted)" }}>
            Select ONLY the website and social profiles that genuinely belong to the company. Unchecked web results will be ignored during verification and typosquat scoring.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
        {renderGroup(
          "Official Website",
          [...discovery.candidates.official_sites, ...customDomains],
          true
        )}
        {renderGroup("LinkedIn", discovery.candidates.linkedin, false, "linkedin")}
        {renderGroup("Instagram", discovery.candidates.instagram, false, "instagram")}
        {renderGroup("X / Twitter", discovery.candidates.twitter, false, "twitter")}
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2.5 pt-3" style={{ borderTop: "1px solid var(--border)" }}>
        <button
          type="button"
          onClick={onSkip}
          className="inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-medium cursor-pointer transition-opacity hover:opacity-80"
          style={{
            backgroundColor: "var(--surface-subtle)",
            color: "var(--text-muted)",
            border: "1px solid var(--border)",
          }}
        >
          <SkipForward className="h-3.5 w-3.5" />
          None of these match — Skip &amp; Continue
        </button>

        <button
          type="button"
          onClick={() => onConfirm(selectedDomains, selectedSocials)}
          className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold text-white cursor-pointer transition-opacity hover:opacity-90"
          style={{ backgroundColor: "var(--accent)" }}
        >
          Confirm Selected &amp; Continue Verification
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </section>
  );
}
