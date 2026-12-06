import { useState } from "react";
import { ShieldCheck, Sun, Moon, HelpCircle, ChevronDown, ChevronUp } from "lucide-react";

interface HeaderProps {
  dark: boolean;
  onToggleTheme: () => void;
}

export function Header({ dark, onToggleTheme }: HeaderProps) {
  const [showHow, setShowHow] = useState(false);

  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-3">
          <div
            className="flex h-10 w-10 items-center justify-center rounded-xl"
            style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
          >
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">JobShield</h1>
            <p className="text-sm" style={{ color: "var(--text-muted)" }}>
              Verify job postings against WHOIS, company web profiles, and deterministic scam rules.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowHow((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-opacity hover:opacity-80 cursor-pointer"
            style={{
              backgroundColor: "var(--surface)",
              color: "var(--text-muted)",
              border: "1px solid var(--border)",
            }}
          >
            <HelpCircle className="h-3.5 w-3.5" />
            How it works
            {showHow ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-opacity hover:opacity-80 cursor-pointer"
            style={{
              backgroundColor: "var(--surface)",
              color: "var(--text)",
              border: "1px solid var(--border)",
            }}
          >
            {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {dark ? "Light" : "Dark"}
          </button>
        </div>
      </div>

      {showHow && (
        <div className="card-surface rounded-xl p-4 mb-4 animate-enter">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs leading-relaxed">
            <div className="subtle-surface rounded-lg p-3">
              <div className="font-semibold mb-1" style={{ color: "var(--accent)" }}>
                1. Extract &amp; Discover
              </div>
              <p style={{ color: "var(--text-muted)" }}>
                Pulls claims from the posting and searches the web for the company&apos;s official website, LinkedIn, Instagram, and X/Twitter.
              </p>
            </div>
            <div className="subtle-surface rounded-lg p-3">
              <div className="font-semibold mb-1" style={{ color: "var(--accent)" }}>
                2. You Confirm Identity
              </div>
              <p style={{ color: "var(--text-muted)" }}>
                You confirm which discovered website or social pages belong to the real company — unconfirmed hits are excluded.
              </p>
            </div>
            <div className="subtle-surface rounded-lg p-3">
              <div className="font-semibold mb-1" style={{ color: "var(--accent)" }}>
                3. Live Verification
              </div>
              <p style={{ color: "var(--text-muted)" }}>
                Checks WHOIS domain age, typosquat similarity against confirmed domains, complaint snippets, and red-flag rules.
              </p>
            </div>
            <div className="subtle-surface rounded-lg p-3">
              <div className="font-semibold mb-1" style={{ color: "var(--accent)" }}>
                4. Deterministic Score
              </div>
              <p style={{ color: "var(--text-muted)" }}>
                Risk score (0–100) and band (0–29 / 30–60 / 61–100) are calculated strictly by Python code rules — never LLM-invented.
              </p>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
