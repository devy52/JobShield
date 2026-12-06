import type {
  AnalysisResult,
  DemoCase,
  DiscoverResponse,
  ExtractedPosting,
  LiveToolItem,
  PartialErrorInfo,
  StageKey,
  UserKnownInputs,
} from "./types";

export interface StageEventPayload {
  type: "stage_start" | "stage_done";
  stage: StageKey;
  label: string;
  elapsed_ms?: number;
  summary?: Record<string, unknown>;
}

export interface StreamHandlers {
  onStage: (ev: StageEventPayload) => void;
  onTool: (ev: LiveToolItem) => void;
  onResult: (res: AnalysisResult) => void;
  onError: (err: PartialErrorInfo) => void;
}

export interface StreamAnalyzePayload extends UserKnownInputs {
  posting_text: string;
  confirmed_domains: string[];
  confirmed_social_profiles: Record<string, string[]>;
  identity_confirmation_used: boolean;
  extracted?: ExtractedPosting;
}

export interface HealthStatus {
  status: string;
  demo_cache_loaded?: boolean;
  demo_count?: number;
  llm_configured?: boolean;
  llm_provider?: string;
}

export async function checkHealth(signal?: AbortSignal): Promise<HealthStatus> {
  const res = await fetch("/api/health", { signal });
  if (!res.ok) {
    throw new Error(`Health check failed (${res.status})`);
  }
  return res.json();
}

export async function fetchDemos(): Promise<DemoCase[]> {
  const res = await fetch("/api/demos");
  if (!res.ok) {
    throw new Error(`Failed to load demo cases (${res.status})`);
  }
  const data = await res.json();
  return data.demos ?? [];
}

export async function discoverCompany(
  postingText: string,
  known: UserKnownInputs,
  signal?: AbortSignal
): Promise<DiscoverResponse> {
  const res = await fetch("/api/discover", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      posting_text: postingText,
      ...known,
    }),
    signal,
  });

  if (!res.ok) {
    const errText = await res.text().catch(() => "");
    throw new Error(errText || `Discovery failed (${res.status})`);
  }
  return res.json();
}

export async function streamAnalysis(
  payload: StreamAnalyzePayload,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch("/api/analyze/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  if (!res.ok || !res.body) {
    const errText = await res.text().catch(() => "");
    handlers.onError({
      message: errText || `Server returned ${res.status}`,
      hint: "Verify the backend server and network connection.",
    });
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatchFrame = (rawFrame: string) => {
    const lines = rawFrame.split(/\r?\n/);
    let eventName = "message";
    const dataLines: string[] = [];

    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }

    if (dataLines.length === 0) return;
    const rawJson = dataLines.join("\n");
    try {
      const parsed = JSON.parse(rawJson);
      if (eventName === "stage") {
        handlers.onStage(parsed as StageEventPayload);
      } else if (eventName === "tool") {
        handlers.onTool(parsed as LiveToolItem);
      } else if (eventName === "result") {
        handlers.onResult(parsed as AnalysisResult);
      } else if (eventName === "error") {
        handlers.onError(parsed as PartialErrorInfo);
      }
    } catch {
      // Ignore malformed SSE keepalive frames
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sepIndex = buffer.indexOf("\n\n");
    while (sepIndex !== -1) {
      const frame = buffer.slice(0, sepIndex).trim();
      buffer = buffer.slice(sepIndex + 2);
      if (frame) dispatchFrame(frame);
      sepIndex = buffer.indexOf("\n\n");
    }
  }

  if (buffer.trim()) {
    dispatchFrame(buffer.trim());
  }
}
