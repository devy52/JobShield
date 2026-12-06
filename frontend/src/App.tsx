import { useEffect, useRef, useState } from "react";
import { AlertTriangle, ChevronDown, ChevronUp, Info, Loader2 } from "lucide-react";
import { checkHealth, discoverCompany, fetchDemos, streamAnalysis } from "./api";
import { Header } from "./components/Header";
import { JourneySteps, type JourneyPhase } from "./components/JourneySteps";
import { PostingInput } from "./components/PostingInput";
import { CompanyConfirmation } from "./components/CompanyConfirmation";
import { PipelineStepper } from "./components/PipelineStepper";
import { VerdictSection } from "./components/VerdictSection";
import { ResultTabs, type ResultTabKey } from "./components/ResultTabs";
import type {
  AnalysisResult,
  DemoCase,
  DiscoverResponse,
  ExtractedPosting,
  LiveToolItem,
  PartialErrorInfo,
  PipelineStageStatus,
  UserKnownInputs,
} from "./types";

const INITIAL_STAGES: PipelineStageStatus[] = [
  { key: "extract", label: "Extract Claims", state: "idle" },
  { key: "redflag_scan", label: "Pattern Scan", state: "idle" },
  { key: "agent_verify", label: "Live Verification", state: "idle" },
  { key: "synthesize", label: "Score & Ground", state: "idle" },
];

const EMPTY_KNOWN: UserKnownInputs = {
  known_domain: "",
  known_linkedin: "",
  known_instagram: "",
  known_twitter: "",
};

function demoDotColor(category: string): string {
  const lower = category.toLowerCase();
  if (lower.includes("obvious")) return "var(--risk-high)";
  if (lower.includes("subtle")) return "var(--risk-medium)";
  return "var(--risk-low)";
}

export default function App() {
  const [dark, setDark] = useState<boolean>(() => {
    try {
      return localStorage.getItem("jobshield_theme") === "dark";
    } catch {
      return false;
    }
  });

  const [postingText, setPostingText] = useState("");
  const [known, setKnown] = useState<UserKnownInputs>(EMPTY_KNOWN);
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  const [discovery, setDiscovery] = useState<DiscoverResponse | null>(null);
  const [stages, setStages] = useState<PipelineStageStatus[]>(INITIAL_STAGES);
  const [tools, setTools] = useState<LiveToolItem[]>([]);
  const [sourceMode, setSourceMode] = useState<"live" | "cached" | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [analyzedText, setAnalyzedText] = useState("");
  const [partialError, setPartialError] = useState<PartialErrorInfo | null>(null);

  // Hidden developer demo drawer state (collapsed by default)
  const [showDevDemos, setShowDevDemos] = useState(false);
  const [demos, setDemos] = useState<DemoCase[]>([]);
  const [demosLoaded, setDemosLoaded] = useState(false);

  // Free-tier cold-start banner state (appears if /api/health takes > 1.5s or fails transiently)
  const [serverWaking, setServerWaking] = useState(false);
  const [serverReady, setServerReady] = useState(false);

  // Guided flow UI state
  const [activeTab, setActiveTab] = useState<ResultTabKey>("why");
  const [inputExpanded, setInputExpanded] = useState(true);

  const timersRef = useRef<number[]>([]);
  const abortRef = useRef<AbortController | null>(null);
  const devDrawerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try {
      localStorage.setItem("jobshield_theme", dark ? "dark" : "light");
    } catch {
      // Ignore storage errors
    }
  }, [dark]);

  useEffect(() => {
    let cancelled = false;
    let attempt = 0;
    const maxAttempts = 15;
    let retryTimer: number | undefined;
    let slowTimer: number | undefined;

    const probe = async () => {
      if (cancelled) return;
      attempt += 1;
      const controller = new AbortController();
      if (attempt === 1) {
        slowTimer = window.setTimeout(() => {
          if (!cancelled) setServerWaking(true);
        }, 1500);
      }

      try {
        await checkHealth(controller.signal);
        if (slowTimer !== undefined) window.clearTimeout(slowTimer);
        if (!cancelled) {
          setServerWaking(false);
          setServerReady(true);
        }
      } catch {
        if (slowTimer !== undefined) window.clearTimeout(slowTimer);
        if (cancelled) return;
        setServerWaking(true);
        if (attempt < maxAttempts) {
          retryTimer = window.setTimeout(probe, 4000);
        }
      }
    };

    void probe();

    return () => {
      cancelled = true;
      if (slowTimer !== undefined) window.clearTimeout(slowTimer);
      if (retryTimer !== undefined) window.clearTimeout(retryTimer);
    };
  }, []);

  useEffect(() => {
    return () => {
      timersRef.current.forEach((id) => window.clearTimeout(id));
      abortRef.current?.abort();
    };
  }, []);

  const clearTimers = () => {
    timersRef.current.forEach((id) => window.clearTimeout(id));
    timersRef.current = [];
  };

  const ensureDemosLoaded = async (): Promise<DemoCase[]> => {
    if (demosLoaded) return demos;
    try {
      const list = await fetchDemos();
      setDemos(list);
      setDemosLoaded(true);
      return list;
    } catch {
      return [];
    }
  };

  const toggleDevDemos = () => {
    const next = !showDevDemos;
    setShowDevDemos(next);
    if (next && !demosLoaded) {
      void ensureDemosLoaded();
    }
  };

  const handleOpenCachedDemoFallback = async () => {
    setShowDevDemos(true);
    const list = await ensureDemosLoaded();
    if (list.length > 0) {
      handleSelectDemo(list[0]);
    } else {
      devDrawerRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  };

  const runVerificationPhase = async (
    trimmedText: string,
    confirmedDomains: string[],
    confirmedSocials: Record<string, string[]>,
    preExtracted?: ExtractedPosting
  ) => {
    clearTimers();
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setDiscovery(null);
    setIsAnalyzing(true);
    setPartialError(null);
    setResult(null);
    setActiveTab("why");
    setInputExpanded(false);
    setTools([]);
    setSourceMode("live");
    setAnalyzedText(trimmedText);
    setStages(INITIAL_STAGES.map((s, idx) => (idx === 0 ? { ...s, state: "running", detail: "Starting..." } : s)));

    try {
      await streamAnalysis(
        {
          posting_text: trimmedText,
          ...known,
          confirmed_domains: confirmedDomains,
          confirmed_social_profiles: confirmedSocials,
          identity_confirmation_used: true,
          extracted: preExtracted,
        },
        {
          onStage: (ev) => {
            setStages((prev) =>
              prev.map((s) =>
                s.key === ev.stage
                  ? {
                      ...s,
                      state: ev.type === "stage_start" ? "running" : "done",
                      elapsed_ms: ev.elapsed_ms ?? s.elapsed_ms,
                      detail: ev.type === "stage_start" ? ev.label : `${ev.elapsed_ms ?? 0} ms`,
                    }
                  : s
              )
            );
          },
          onTool: (toolEv) => {
            setTools((prev) => [...prev, toolEv]);
          },
          onResult: (finalResult) => {
            setResult(finalResult);
            setActiveTab("why");
            setInputExpanded(false);
            setIsAnalyzing(false);
          },
          onError: (errInfo) => {
            setPartialError(errInfo);
            setStages((prev) =>
              prev.map((s) => (s.state === "running" ? { ...s, state: "error", detail: "Failed" } : s))
            );
            setIsAnalyzing(false);
          },
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setPartialError({
          message: String(err),
          hint: "Connection interrupted while streaming verification events.",
        });
        setIsAnalyzing(false);
      }
    }
  };

  const handleAnalyzeStart = async () => {
    const trimmed = postingText.trim();
    if (!trimmed) return;

    clearTimers();
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsDiscovering(true);
    setDiscovery(null);
    setPartialError(null);
    setResult(null);
    setActiveTab("why");
    setInputExpanded(false);
    setTools([]);
    setSourceMode("live");
    setAnalyzedText(trimmed);
    setStages([
      { key: "extract", label: "Extract Claims", state: "running", detail: "Searching company site & socials..." },
      { key: "redflag_scan", label: "Pattern Scan", state: "idle" },
      { key: "agent_verify", label: "Live Verification", state: "idle" },
      { key: "synthesize", label: "Score & Ground", state: "idle" },
    ]);

    try {
      const disc = await discoverCompany(trimmed, known, controller.signal);
      setIsDiscovering(false);

      if (disc.needs_confirmation) {
        setStages([
          {
            key: "extract",
            label: "Extract Claims",
            state: "done",
            detail: disc.company_name || "Awaiting identity confirmation",
          },
          { key: "redflag_scan", label: "Pattern Scan", state: "idle" },
          { key: "agent_verify", label: "Live Verification", state: "idle" },
          { key: "synthesize", label: "Score & Ground", state: "idle" },
        ]);
        setDiscovery(disc);
      } else {
        // Only user-provided profiles (if any) exist; proceed directly
        const userDomains = disc.candidates.official_sites
          .filter((i) => i.pre_confirmed && i.domain)
          .map((i) => i.domain!);
        const userSocials: Record<string, string[]> = {
          linkedin: disc.candidates.linkedin.filter((i) => i.pre_confirmed).map((i) => i.url),
          instagram: disc.candidates.instagram.filter((i) => i.pre_confirmed).map((i) => i.url),
          twitter: disc.candidates.twitter.filter((i) => i.pre_confirmed).map((i) => i.url),
        };
        await runVerificationPhase(trimmed, userDomains, userSocials, disc.extracted);
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setIsDiscovering(false);
        setPartialError({
          message: String(err),
          hint: "Company discovery request failed.",
        });
      }
    }
  };

  const handleSelectDemo = (demo: DemoCase) => {
    clearTimers();
    abortRef.current?.abort();
    setIsDiscovering(false);
    setIsAnalyzing(false);
    setDiscovery(null);
    setPartialError(null);
    setPostingText(demo.posting_text.trim());
    setAnalyzedText(demo.posting_text.trim());
    setSourceMode("cached");
    setResult(null);
    setActiveTab("why");
    setInputExpanded(false);
    setTools([]);

    const toolList: LiveToolItem[] = demo.result.agent_findings.map((f) => ({
      tool: f.tool,
      elapsed_ms: 0,
      status:
        f.raw?.domain_not_registered || f.raw?.newly_registered
          ? "warn"
          : f.raw?.lookup_failed || f.raw?.search_failed
          ? "muted"
          : "ok",
      summary: f.summary.slice(0, 32),
    }));

    setStages([
      { key: "extract", label: "Extract Claims", state: "running", detail: "Reading cached facts..." },
      { key: "redflag_scan", label: "Pattern Scan", state: "idle" },
      { key: "agent_verify", label: "Live Verification", state: "idle" },
      { key: "synthesize", label: "Score & Ground", state: "idle" },
    ]);

    timersRef.current.push(
      window.setTimeout(() => {
        setStages([
          { key: "extract", label: "Extract Claims", state: "done", detail: demo.result.extracted.company_name || "Parsed" },
          { key: "redflag_scan", label: "Pattern Scan", state: "done", detail: `${demo.result.redflag_scan.total_hits} phrase hit(s)` },
          { key: "agent_verify", label: "Live Verification", state: "running", detail: "Replaying tool findings..." },
          { key: "synthesize", label: "Score & Ground", state: "idle" },
        ]);
        setTools(toolList);
      }, 160),
      window.setTimeout(() => {
        setStages([
          { key: "extract", label: "Extract Claims", state: "done", detail: demo.result.extracted.company_name || "Parsed" },
          { key: "redflag_scan", label: "Pattern Scan", state: "done", detail: `${demo.result.redflag_scan.total_hits} phrase hit(s)` },
          { key: "agent_verify", label: "Live Verification", state: "done", detail: `${toolList.length} tool call(s)` },
          { key: "synthesize", label: "Score & Ground", state: "done", detail: `${demo.result.verdict.risk_score}/100` },
        ]);
        setResult(demo.result);
      }, 420)
    );
  };

  const handleClear = () => {
    clearTimers();
    abortRef.current?.abort();
    setIsDiscovering(false);
    setIsAnalyzing(false);
    setDiscovery(null);
    setPostingText("");
    setKnown(EMPTY_KNOWN);
    setResult(null);
    setActiveTab("why");
    setInputExpanded(true);
    setAnalyzedText("");
    setPartialError(null);
    setTools([]);
    setSourceMode(null);
    setStages(INITIAL_STAGES);
  };

  const isBusy = isDiscovering || isAnalyzing;
  const busyLabel = isDiscovering ? "Finding company profiles..." : "Checking posting...";

  const journeyPhase: JourneyPhase = result
    ? "verdict"
    : discovery
    ? "confirm"
    : isBusy
    ? "scanning"
    : "paste";

  const summaryTitle = result
    ? [result.extracted.company_name, result.extracted.job_title].filter(Boolean).join(" · ") ||
      analyzedText.slice(0, 72)
    : analyzedText.slice(0, 72);

  return (
    <div className="min-h-screen px-4 py-6 sm:px-6 lg:px-8 flex flex-col">
      <main className="mx-auto max-w-5xl w-full flex-1">
        <Header dark={dark} onToggleTheme={() => setDark((d) => !d)} />

        <JourneySteps
          phase={journeyPhase}
          onSelectPaste={() => setInputExpanded(true)}
        />

        {serverWaking && !serverReady && (
          <div
            role="status"
            aria-live="polite"
            className="card-surface rounded-xl px-4 py-2.5 mb-4 flex flex-wrap items-center justify-between gap-2 text-xs animate-enter"
            style={{ borderColor: "var(--border-strong)" }}
          >
            <div className="flex items-center gap-2">
              <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" style={{ color: "var(--accent)" }} />
              <span>
                Waking up server (~30s on free tier)...
              </span>
            </div>
            <button
              type="button"
              onClick={() => void handleOpenCachedDemoFallback()}
              className="font-semibold underline underline-offset-2 cursor-pointer hover:opacity-80"
              style={{ color: "var(--accent)" }}
            >
              Load a cached demo
            </button>
          </div>
        )}

        <PostingInput
          postingText={postingText}
          known={known}
          isBusy={isBusy}
          busyLabel={busyLabel}
          collapsed={Boolean((result || discovery || isBusy || partialError) && !inputExpanded)}
          summaryTitle={summaryTitle}
          onExpand={() => setInputExpanded(true)}
          onChangeText={setPostingText}
          onChangeKnown={setKnown}
          onAnalyze={handleAnalyzeStart}
          onClear={handleClear}
        />

        {!result && <PipelineStepper stages={stages} tools={tools} sourceMode={sourceMode} />}

        {discovery && (
          <CompanyConfirmation
            discovery={discovery}
            onConfirm={(domains, socials) =>
              runVerificationPhase(analyzedText, domains, socials, discovery.extracted)
            }
            onSkip={() => runVerificationPhase(analyzedText, [], {}, discovery.extracted)}
          />
        )}

        {partialError && (
          <section className="card-surface rounded-2xl p-5 mb-5 animate-enter">
            <div className="flex items-start gap-3">
              <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" style={{ color: "var(--risk-medium)" }} />
              <div className="flex-1 min-w-0">
                <h2 className="text-sm font-bold">Verification could not complete</h2>
                <p className="text-xs mt-1" style={{ color: "var(--text-muted)" }}>
                  {partialError.hint}
                </p>
                <div className="mt-2 rounded-lg p-2.5 text-xs font-mono-code break-all subtle-surface" style={{ color: "var(--text-muted)" }}>
                  {partialError.message}
                </div>
                <div className="mt-3">
                  <button
                    type="button"
                    onClick={() => void handleOpenCachedDemoFallback()}
                    className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer transition-opacity hover:opacity-80"
                    style={{
                      backgroundColor: "var(--surface-subtle)",
                      color: "var(--text)",
                      border: "1px solid var(--border-strong)",
                    }}
                  >
                    Try a cached demo snapshot
                  </button>
                </div>
              </div>
            </div>
          </section>
        )}

        {result && (
          <>
            {result.analysis_mode === "partial_deterministic" && (
              <section className="card-surface rounded-2xl p-4 mb-4 animate-enter flex items-start gap-3">
                <Info className="h-4 w-4 shrink-0 mt-0.5" style={{ color: "var(--risk-medium)" }} />
                <div className="text-xs leading-relaxed">
                  <span className="font-semibold">Partial deterministic analysis (LLM offline): </span>
                  <span style={{ color: "var(--text-muted)" }}>
                    {result.llm_warning || "Score reflects deterministic pattern rules, live WHOIS, and confirmed-domain similarity."}
                  </span>
                </div>
              </section>
            )}

            <VerdictSection result={result} onSelectTab={setActiveTab} />
            <ResultTabs
              result={result}
              postingText={analyzedText}
              activeTab={activeTab}
              onChangeTab={setActiveTab}
              stages={stages}
              tools={tools}
              sourceMode={sourceMode}
            />
          </>
        )}
      </main>

      {/* Low-profile collapsed developer demo drawer, out of sight from the main detector */}
      <footer ref={devDrawerRef} className="mx-auto max-w-5xl w-full mt-10 pt-4" style={{ borderTop: "1px solid var(--border)" }}>
        <div className="flex items-center justify-between text-[11px]" style={{ color: "var(--text-muted)" }}>
          <span>JobShield · Deterministic Risk Engine</span>
          <button
            type="button"
            onClick={toggleDevDemos}
            className="inline-flex items-center gap-1 hover:opacity-80 cursor-pointer"
            style={{ color: "var(--text-muted)" }}
          >
            Developer sample snapshots
            {showDevDemos ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>
        </div>

        {showDevDemos && (
          <div className="mt-3 flex flex-wrap gap-2 animate-enter">
            {demos.map((demo) => (
              <button
                key={demo.id}
                type="button"
                disabled={isBusy}
                onClick={() => handleSelectDemo(demo)}
                className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-medium cursor-pointer transition-opacity hover:opacity-80 disabled:opacity-50"
                style={{
                  backgroundColor: "var(--surface)",
                  color: "var(--text-muted)",
                  border: "1px solid var(--border)",
                }}
              >
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ backgroundColor: demoDotColor(demo.category) }}
                />
                {demo.label}
              </button>
            ))}
          </div>
        )}
      </footer>
    </div>
  );
}
