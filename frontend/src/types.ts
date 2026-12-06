export type RiskLabel = "low" | "medium" | "high";

export interface RiskFlags {
  has_upfront_payment: boolean;
  has_fake_check_or_reshipping: boolean;
  has_no_interview_pressure: boolean;
  has_unrealistic_pay: boolean;
}

export interface ExtractedPosting {
  company_name: string | null;
  job_title?: string | null;
  location?: string | null;
  employment_type?: string | null;
  experience_level?: string | null;
  claimed_domain: string | null;
  claimed_email: string | null;
  claimed_email_domain: string | null;
  salary_range: string | null;
  remote_flag: boolean;
  contact_channel: string | null;
  red_flag_phrases: string[];
  risk_flags: RiskFlags;
}

export interface RedFlagScan {
  categories_triggered: string[];
  matches: Record<string, string[]>;
  total_hits: number;
}

export interface ToolFinding {
  tool: string;
  summary: string;
  raw: Record<string, unknown>;
}

export interface DomainSimilarity {
  claimed_domain: string;
  best_match: string | null;
  similarity_ratio: number;
  core_label_ratio: number;
  exact_match: boolean;
  typosquat_suspected: boolean;
  no_official_domain_found: boolean;
}

export interface RiskVerdict {
  risk_score: number;
  risk_label: RiskLabel;
  evidence: string[];
  explanation: string;
}

export interface ScoreBreakdownItem {
  id: string;
  label: string;
  category: "domain" | "pattern" | "channel";
  points: number;
  detail: string;
}

export interface ConfirmedProfiles {
  official_domains: string[];
  social_profiles: Record<string, string[]>;
  confirmation_used: boolean;
}

export interface OpenRoleItem {
  title: string;
  location: string;
  url: string;
}

export interface SalaryReference {
  title: string;
  url: string;
  snippet: string;
}

export interface WebsiteMeta {
  reachable: boolean;
  final_url: string | null;
  title: string | null;
  description: string | null;
}

export interface CompanySnapshot {
  company_name: string | null;
  official_domain: string | null;
  website_meta: WebsiteMeta | null;
  actively_hiring: boolean | null;
  hiring_source: string | null;
  open_roles_count: number | null;
  sample_roles: OpenRoleItem[];
  role_match_found: boolean | null;
  matched_role: OpenRoleItem | null;
  salary_annualized_note: string | null;
  salary_references: SalaryReference[];
}

export interface AnalysisResult {
  extracted: ExtractedPosting;
  redflag_scan: RedFlagScan;
  agent_findings: ToolFinding[];
  domain_similarity: DomainSimilarity | null;
  agent_notes: string;
  verdict: RiskVerdict;
  score_breakdown: ScoreBreakdownItem[];
  computed_breakdown_score?: number;
  analysis_mode?: "full_llm" | "partial_deterministic" | "cached_demo";
  llm_warning?: string | null;
  confirmed_profiles?: ConfirmedProfiles;
  company_snapshot?: CompanySnapshot | null;
}

export interface DemoCase {
  id: string;
  label: string;
  category: string;
  posting_text: string;
  result: AnalysisResult;
}

export interface DiscoverCandidateItem {
  domain?: string;
  url: string;
  title: string;
  snippet: string;
  source: "user" | "web";
  pre_confirmed: boolean;
}

export interface DiscoverCandidates {
  official_sites: DiscoverCandidateItem[];
  linkedin: DiscoverCandidateItem[];
  instagram: DiscoverCandidateItem[];
  twitter: DiscoverCandidateItem[];
  search_errors?: string[];
}

export interface DiscoverResponse {
  extracted: ExtractedPosting;
  extraction_mode: "llm" | "deterministic_fallback";
  llm_warning: string | null;
  company_name: string | null;
  candidates: DiscoverCandidates;
  needs_confirmation: boolean;
}

export interface UserKnownInputs {
  known_domain: string;
  known_linkedin: string;
  known_instagram: string;
  known_twitter: string;
}

export type StageKey = "extract" | "redflag_scan" | "agent_verify" | "synthesize";
export type StageState = "idle" | "running" | "done" | "error";

export interface PipelineStageStatus {
  key: StageKey;
  label: string;
  state: StageState;
  elapsed_ms?: number | null;
  detail?: string;
}

export interface LiveToolItem {
  tool: string;
  elapsed_ms: number;
  status: "ok" | "warn" | "muted";
  summary: string;
}

export interface PartialErrorInfo {
  message: string;
  hint: string;
  partial_redflag_scan?: RedFlagScan;
}
