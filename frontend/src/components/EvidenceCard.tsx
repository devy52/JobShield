import { Quote, CheckCircle2 } from "lucide-react";

interface EvidenceCardProps {
  evidence: string[];
  redFlagPhrases: string[];
}

export function EvidenceCard({ evidence, redFlagPhrases }: EvidenceCardProps) {
  return (
    <section className="card-surface rounded-2xl p-5 mb-5 animate-enter">
      <h2 className="text-sm font-bold mb-3">Grounded Evidence</h2>
      <ul className="space-y-2">
        {evidence.map((item, idx) => (
          <li
            key={idx}
            className="subtle-surface rounded-xl px-3.5 py-2.5 text-sm leading-relaxed flex items-start gap-2.5"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" style={{ color: "var(--accent)" }} />
            <span>{item}</span>
          </li>
        ))}
      </ul>

      {redFlagPhrases.length > 0 && (
        <div className="mt-4 pt-3" style={{ borderTop: "1px solid var(--border)" }}>
          <div className="flex items-center gap-1.5 text-xs font-medium mb-2" style={{ color: "var(--text-muted)" }}>
            <Quote className="h-3.5 w-3.5" />
            Verbatim phrases flagged from text
          </div>
          <div className="flex flex-wrap gap-2">
            {redFlagPhrases.map((phrase, i) => (
              <span
                key={i}
                className="rounded-lg px-2.5 py-1 text-xs font-mono-code"
                style={{
                  backgroundColor: "var(--risk-medium-bg)",
                  color: "var(--risk-medium)",
                }}
              >
                &ldquo;{phrase}&rdquo;
              </span>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
