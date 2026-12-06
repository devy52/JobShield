import { useState } from "react";
import {
  Search,
  Globe,
  RotateCcw,
  ChevronDown,
  ChevronUp,
  Mail,
  MessageCircle,
  Briefcase,
  FileBadge2,
  Pencil,
  PlusCircle,
} from "lucide-react";
import type { UserKnownInputs } from "../types";

interface PostingInputProps {
  postingText: string;
  known: UserKnownInputs;
  isBusy: boolean;
  busyLabel: string;
  collapsed?: boolean;
  summaryTitle?: string;
  onExpand?: () => void;
  onChangeText: (text: string) => void;
  onChangeKnown: (updated: UserKnownInputs) => void;
  onAnalyze: () => void;
  onClear: () => void;
}

const SOURCE_CHIPS = [
  { icon: Briefcase, label: "Job Listing" },
  { icon: Mail, label: "Email" },
  { icon: MessageCircle, label: "WhatsApp / Telegram" },
  { icon: FileBadge2, label: "Offer Letter" },
] as const;

export function PostingInput({
  postingText,
  known,
  isBusy,
  busyLabel,
  collapsed = false,
  summaryTitle,
  onExpand,
  onChangeText,
  onChangeKnown,
  onAnalyze,
  onClear,
}: PostingInputProps) {
  const [showKnownPanel, setShowKnownPanel] = useState(false);

  const hasAnyKnown = Boolean(
    known.known_domain.trim() ||
      known.known_linkedin.trim() ||
      known.known_instagram.trim() ||
      known.known_twitter.trim()
  );

  if (collapsed) {
    return (
      <section className="card-surface rounded-2xl px-4 py-3 mb-4 animate-enter" aria-label="Analyzed posting summary">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="min-w-0 flex-1">
            <div className="text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
              Analyzed Posting
            </div>
            <div className="text-sm font-semibold truncate mt-0.5" title={summaryTitle || postingText.trim()}>
              {summaryTitle || postingText.trim().slice(0, 80) || "Submitted job posting"}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {onExpand && (
              <button
                type="button"
                onClick={onExpand}
                className="inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium cursor-pointer transition-opacity hover:opacity-80"
                style={{
                  backgroundColor: "var(--surface-subtle)",
                  color: "var(--text)",
                  border: "1px solid var(--border)",
                }}
              >
                <Pencil className="h-3.5 w-3.5" />
                Edit Posting
              </button>
            )}
            <button
              type="button"
              onClick={onClear}
              className="inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold text-white cursor-pointer transition-opacity hover:opacity-90"
              style={{ backgroundColor: "var(--accent)" }}
            >
              <PlusCircle className="h-3.5 w-3.5" />
              New Check
            </button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="card-surface rounded-2xl p-5 mb-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
        <label htmlFor="posting-textarea" className="text-xs font-semibold uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
          Paste Job Posting or Recruiter Message
        </label>
        <div className="flex flex-wrap items-center gap-1.5">
          {SOURCE_CHIPS.map(({ icon: Icon, label }) => (
            <span
              key={label}
              className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text-muted)",
                border: "1px solid var(--border)",
              }}
            >
              <Icon className="h-2.5 w-2.5" />
              {label}
            </span>
          ))}
        </div>
      </div>

      <textarea
        id="posting-textarea"
        value={postingText}
        onChange={(e) => onChangeText(e.target.value)}
        rows={5}
        placeholder="Paste the full job posting, offer letter, or recruiter WhatsApp / email message here..."
        className="w-full rounded-xl p-3.5 text-sm leading-relaxed outline-none resize-y font-mono-code transition-colors focus:ring-2 focus:ring-[var(--accent)]"
        style={{
          backgroundColor: "var(--surface-subtle)",
          color: "var(--text)",
          border: "1px solid var(--border)",
        }}
      />

      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => setShowKnownPanel((v) => !v)}
          className="inline-flex items-center gap-1.5 text-xs font-medium cursor-pointer hover:opacity-80"
          style={{ color: hasAnyKnown ? "var(--accent)" : "var(--text-muted)" }}
        >
          <Globe className="h-3.5 w-3.5" />
          Know their official website or social pages? (optional)
          {showKnownPanel ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>

        <div className="flex items-center gap-2 ml-auto">
          {(postingText.trim() || hasAnyKnown) && (
            <button
              type="button"
              disabled={isBusy}
              onClick={onClear}
              className="inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium cursor-pointer transition-opacity hover:opacity-80 disabled:opacity-50"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text-muted)",
                border: "1px solid var(--border)",
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Clear
            </button>
          )}
          <button
            type="button"
            disabled={isBusy || !postingText.trim()}
            onClick={onAnalyze}
            className="inline-flex items-center gap-2 rounded-xl px-5 py-2 text-sm font-semibold text-white cursor-pointer transition-all hover:opacity-90 disabled:opacity-45 disabled:cursor-not-allowed"
            style={{ backgroundColor: "var(--accent)" }}
          >
            <Search className="h-4 w-4" />
            {isBusy ? busyLabel : "Analyze Posting"}
          </button>
        </div>
      </div>

      {showKnownPanel && (
        <div
          className="mt-3 pt-3 grid grid-cols-1 sm:grid-cols-2 gap-2.5 animate-enter"
          style={{ borderTop: "1px solid var(--border)" }}
        >
          <div>
            <label htmlFor="known-domain" className="block text-[11px] font-medium mb-1" style={{ color: "var(--text-muted)" }}>
              Official Website
            </label>
            <input
              id="known-domain"
              type="text"
              value={known.known_domain}
              onChange={(e) => onChangeKnown({ ...known, known_domain: e.target.value })}
              placeholder="e.g. stripe.com or amazon.jobs"
              className="w-full rounded-xl px-3 py-2 text-xs font-mono-code outline-none"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text)",
                border: "1px solid var(--border)",
              }}
            />
          </div>

          <div>
            <label htmlFor="known-linkedin" className="block text-[11px] font-medium mb-1" style={{ color: "var(--text-muted)" }}>
              LinkedIn Company Page
            </label>
            <input
              id="known-linkedin"
              type="text"
              value={known.known_linkedin}
              onChange={(e) => onChangeKnown({ ...known, known_linkedin: e.target.value })}
              placeholder="e.g. https://linkedin.com/company/stripe"
              className="w-full rounded-xl px-3 py-2 text-xs font-mono-code outline-none"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text)",
                border: "1px solid var(--border)",
              }}
            />
          </div>

          <div>
            <label htmlFor="known-instagram" className="block text-[11px] font-medium mb-1" style={{ color: "var(--text-muted)" }}>
              Instagram URL or @handle
            </label>
            <input
              id="known-instagram"
              type="text"
              value={known.known_instagram}
              onChange={(e) => onChangeKnown({ ...known, known_instagram: e.target.value })}
              placeholder="e.g. @stripehq or https://instagram.com/..."
              className="w-full rounded-xl px-3 py-2 text-xs font-mono-code outline-none"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text)",
                border: "1px solid var(--border)",
              }}
            />
          </div>

          <div>
            <label htmlFor="known-twitter" className="block text-[11px] font-medium mb-1" style={{ color: "var(--text-muted)" }}>
              X / Twitter URL or @handle
            </label>
            <input
              id="known-twitter"
              type="text"
              value={known.known_twitter}
              onChange={(e) => onChangeKnown({ ...known, known_twitter: e.target.value })}
              placeholder="e.g. @stripe or https://x.com/stripe"
              className="w-full rounded-xl px-3 py-2 text-xs font-mono-code outline-none"
              style={{
                backgroundColor: "var(--surface-subtle)",
                color: "var(--text)",
                border: "1px solid var(--border)",
              }}
            />
          </div>
        </div>
      )}
    </section>
  );
}
