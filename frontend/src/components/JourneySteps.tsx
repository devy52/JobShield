import { CheckCircle2, FileText, ShieldCheck, UserCheck } from "lucide-react";

export type JourneyPhase = "paste" | "confirm" | "scanning" | "verdict";

interface JourneyStepsProps {
  phase: JourneyPhase;
  onSelectPaste?: () => void;
}

const STEPS = [
  { key: "paste", number: 1, label: "Paste Posting", Icon: FileText },
  { key: "confirm", number: 2, label: "Confirm Company", Icon: UserCheck },
  { key: "verdict", number: 3, label: "Scam Verdict", Icon: ShieldCheck },
] as const;

function getStepState(
  stepKey: "paste" | "confirm" | "verdict",
  phase: JourneyPhase
): "done" | "active" | "upcoming" {
  if (phase === "paste") {
    return stepKey === "paste" ? "active" : "upcoming";
  }
  if (phase === "confirm") {
    if (stepKey === "paste") return "done";
    return stepKey === "confirm" ? "active" : "upcoming";
  }
  if (phase === "scanning") {
    if (stepKey === "paste" || stepKey === "confirm") return "done";
    return "active";
  }
  // verdict phase
  if (stepKey === "verdict") return "active";
  return "done";
}

export function JourneySteps({ phase, onSelectPaste }: JourneyStepsProps) {
  return (
    <nav aria-label="Verification workflow steps" className="mb-4">
      <ol className="grid grid-cols-3 gap-2">
        {STEPS.map((step) => {
          const state = getStepState(step.key, phase);
          const isDone = state === "done";
          const isActive = state === "active";
          const clickable = step.key === "paste" && phase === "verdict" && Boolean(onSelectPaste);
          const { Icon } = step;

          return (
            <li key={step.key}>
              <button
                type="button"
                disabled={!clickable}
                onClick={clickable ? onSelectPaste : undefined}
                className={`w-full rounded-xl px-2.5 py-2 flex items-center gap-2 text-left transition-all ${
                  clickable ? "cursor-pointer hover:opacity-85" : "cursor-default"
                }`}
                style={{
                  backgroundColor: isActive
                    ? "var(--accent-soft)"
                    : isDone
                    ? "var(--surface)"
                    : "var(--surface-subtle)",
                  border: `1px solid ${isActive ? "var(--accent)" : "var(--border)"}`,
                }}
              >
                <span
                  className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-xs font-semibold transition-colors"
                  style={{
                    backgroundColor: isDone
                      ? "var(--risk-low-bg)"
                      : isActive
                      ? "var(--accent)"
                      : "var(--surface)",
                    color: isDone
                      ? "var(--risk-low)"
                      : isActive
                      ? "#ffffff"
                      : "var(--text-muted)",
                    border: isDone || isActive ? "none" : "1px solid var(--border)",
                  }}
                >
                  {isDone ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Icon className="h-3.5 w-3.5" />}
                </span>
                <div className="min-w-0">
                  <div className="text-[10px] font-mono-code leading-none mb-0.5" style={{ color: "var(--text-muted)" }}>
                    STEP {step.number}
                  </div>
                  <div
                    className="text-xs font-semibold truncate"
                    style={{ color: isActive || isDone ? "var(--text)" : "var(--text-muted)" }}
                  >
                    {step.label}
                  </div>
                </div>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
