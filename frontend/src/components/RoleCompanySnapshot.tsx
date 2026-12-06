import {
  BadgeCheck,
  Briefcase,
  Building2,
  Clock,
  DollarSign,
  ExternalLink,
  Flame,
  Globe,
  HelpCircle,
  MapPin,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import type { AnalysisResult } from "../types";

interface RoleCompanySnapshotProps {
  result: AnalysisResult;
}

function safeHref(url: unknown): string | null {
  if (typeof url !== "string") return null;
  if (url.startsWith("https://") || url.startsWith("http://")) return url;
  return null;
}

function formatWhoisAge(ageDays: unknown): string | null {
  if (typeof ageDays !== "number" || ageDays < 0) return null;
  if (ageDays >= 365) {
    return `${(ageDays / 365).toFixed(1)} yrs`;
  }
  return `${ageDays} days`;
}

export function RoleCompanySnapshot({ result }: RoleCompanySnapshotProps) {
  const { extracted, domain_similarity: sim, confirmed_profiles: confirmed, company_snapshot: snap } = result;
  const whoisFinding = result.agent_findings.find((f) => f.tool === "whois_lookup");
  const whoisRaw = whoisFinding?.raw;

  const companyName = snap?.company_name || extracted.company_name || "Unknown Company";
  const officialDomain =
    snap?.official_domain ||
    confirmed?.official_domains?.[0] ||
    (sim?.exact_match ? sim.best_match : null);

  const hasMismatch = Boolean(sim?.typosquat_suspected || whoisRaw?.domain_not_registered);
  const isVerifiedCompany =
    !hasMismatch &&
    Boolean(officialDomain) &&
    (Boolean(sim?.exact_match) || Boolean(snap?.website_meta?.reachable)) &&
    !whoisRaw?.newly_registered;

  let verifLabel = "Unverified Company";
  let verifColor = "var(--text-muted)";
  let verifBg = "var(--surface-subtle)";
  let VerifIcon = HelpCircle;

  if (hasMismatch) {
    verifLabel = "Domain Mismatch";
    verifColor = "var(--risk-high)";
    verifBg = "var(--risk-high-bg)";
    VerifIcon = ShieldAlert;
  } else if (isVerifiedCompany) {
    verifLabel = "Verified Company";
    verifColor = "var(--risk-low)";
    verifBg = "var(--risk-low-bg)";
    VerifIcon = BadgeCheck;
  } else if (officialDomain) {
    verifLabel = "Confirmed Profile";
    verifColor = "var(--accent)";
    verifBg = "var(--accent-soft)";
    VerifIcon = BadgeCheck;
  }

  const ageLabel = formatWhoisAge(whoisRaw?.age_days);
  const socialMap = confirmed?.social_profiles || {};

  const activelyHiring = snap?.actively_hiring === true;
  const openRolesCount = snap?.open_roles_count;
  const hiringLabel = activelyHiring
    ? openRolesCount != null
      ? `Actively Hiring · ${openRolesCount} open roles`
      : "Actively Hiring · Official careers active"
    : "Hiring footprint unverified";

  return (
    <section className="card-surface rounded-2xl p-5 mb-5 animate-enter" aria-label="Company and role snapshot">
      {/* Header Row */}
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 mb-1.5">
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 shrink-0" style={{ color: "var(--accent)" }} />
              <h2 className="text-base font-bold">{companyName}</h2>
            </div>

            <span
              className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
              style={{ backgroundColor: verifBg, color: verifColor }}
            >
              <VerifIcon className="h-3.5 w-3.5" />
              {verifLabel}
            </span>

            <span
              className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
              style={{
                backgroundColor: activelyHiring ? "var(--risk-low-bg)" : "var(--surface-subtle)",
                color: activelyHiring ? "var(--risk-low)" : "var(--text-muted)",
              }}
            >
              <Flame className="h-3 w-3" />
              {hiringLabel}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs" style={{ color: "var(--text-muted)" }}>
            {officialDomain && (
              <a
                href={`https://${officialDomain}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-mono-code hover:underline"
                style={{ color: "var(--accent)" }}
              >
                <Globe className="h-3.5 w-3.5" />
                {officialDomain}
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
            {ageLabel && !whoisRaw?.domain_not_registered && (
              <span className="font-mono-code text-[11px]">· Domain age: {ageLabel}</span>
            )}
            {Object.entries(socialMap).flatMap(([plat, urls]) =>
              urls.map((url) => {
                const href = safeHref(url);
                return href ? (
                  <a
                    key={`${plat}-${url}`}
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-mono-code hover:underline"
                    style={{
                      backgroundColor: "var(--surface-subtle)",
                      border: "1px solid var(--border)",
                      color: "var(--text)",
                    }}
                  >
                    {plat}
                    <ExternalLink className="h-2.5 w-2.5" />
                  </a>
                ) : null;
              })
            )}
          </div>

          {(snap?.website_meta?.description || snap?.website_meta?.title) && (
            <p className="mt-2 text-xs leading-relaxed line-clamp-2" style={{ color: "var(--text-muted)" }}>
              {snap.website_meta.description || snap.website_meta.title}
            </p>
          )}
        </div>
      </div>

      {/* Role Overview Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 mb-4">
        <div className="subtle-surface rounded-xl p-3">
          <div className="flex items-center gap-1.5 text-[11px] mb-1" style={{ color: "var(--text-muted)" }}>
            <Briefcase className="h-3.5 w-3.5" />
            Role Title
          </div>
          <div className="text-xs font-semibold truncate" title={extracted.job_title || "Not stated"}>
            {extracted.job_title || "Not stated"}
          </div>
        </div>

        <div className="subtle-surface rounded-xl p-3">
          <div className="flex items-center gap-1.5 text-[11px] mb-1" style={{ color: "var(--text-muted)" }}>
            <MapPin className="h-3.5 w-3.5" />
            Location &amp; Mode
          </div>
          <div className="text-xs font-semibold truncate">
            {extracted.location || (extracted.remote_flag ? "Remote" : "Not stated")}
            {extracted.location && extracted.remote_flag && !extracted.location.toLowerCase().includes("remote")
              ? " · Remote"
              : ""}
          </div>
        </div>

        <div className="subtle-surface rounded-xl p-3">
          <div className="flex items-center gap-1.5 text-[11px] mb-1" style={{ color: "var(--text-muted)" }}>
            <Clock className="h-3.5 w-3.5" />
            Type &amp; Experience
          </div>
          <div className="text-xs font-semibold truncate">
            {[extracted.employment_type, extracted.experience_level].filter(Boolean).join(" · ") || "Not stated"}
          </div>
        </div>

        <div className="subtle-surface rounded-xl p-3">
          <div className="flex items-center gap-1.5 text-[11px] mb-1" style={{ color: "var(--text-muted)" }}>
            <DollarSign className="h-3.5 w-3.5" />
            Stated Compensation
          </div>
          <div className="text-xs font-semibold font-mono-code truncate" title={extracted.salary_range || "Not stated"}>
            {extracted.salary_range || "Not stated"}
          </div>
          {snap?.salary_annualized_note && (
            <div className="text-[10px] mt-0.5 font-mono-code" style={{ color: "var(--text-muted)" }}>
              {snap.salary_annualized_note}
            </div>
          )}
        </div>
      </div>

      {/* Official Role Match Strip */}
      {snap && snap.role_match_found !== null && (
        <div
          className="rounded-xl p-3 mb-4 text-xs flex flex-wrap items-center justify-between gap-2"
          style={{
            backgroundColor: snap.role_match_found ? "var(--risk-low-bg)" : "var(--risk-medium-bg)",
            color: snap.role_match_found ? "var(--risk-low)" : "var(--risk-medium)",
          }}
        >
          <span className="font-semibold">
            {snap.role_match_found
              ? `Pasted role matches live listing on official ${snap.hiring_source} board`
              : `Pasted role title not found among ${snap.open_roles_count ?? "checked"} live openings on ${snap.hiring_source} — verify directly`}
          </span>
          {snap.matched_role && safeHref(snap.matched_role.url) && (
            <a
              href={safeHref(snap.matched_role.url)!}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-mono-code underline"
            >
              {snap.matched_role.title}
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      )}

      {/* Two-Column Peek: Live Open Roles + Public Salary References */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        <div className="subtle-surface rounded-xl p-3.5">
          <div className="flex items-center justify-between gap-2 mb-2.5">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold">
              <Briefcase className="h-3.5 w-3.5" style={{ color: "var(--accent)" }} />
              Live Open Roles{snap?.hiring_source ? ` (${snap.hiring_source})` : ""}
            </span>
            {openRolesCount != null && (
              <span className="text-[11px] font-mono-code" style={{ color: "var(--text-muted)" }}>
                {openRolesCount} total
              </span>
            )}
          </div>

          {!snap || snap.sample_roles.length === 0 ? (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              No public ATS job board (Greenhouse / Lever / Ashby) or official careers listings detected for{" "}
              {officialDomain || companyName}.
            </p>
          ) : (
            <div className="space-y-1.5">
              {snap.sample_roles.map((role, idx) => {
                const href = safeHref(role.url);
                return (
                  <div
                    key={`${role.title}-${idx}`}
                    className="rounded-lg p-2 text-xs flex items-center justify-between gap-2"
                    style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
                  >
                    <div className="min-w-0">
                      <div className="font-medium truncate">{role.title}</div>
                      {role.location && (
                        <div className="text-[11px] truncate" style={{ color: "var(--text-muted)" }}>
                          {role.location}
                        </div>
                      )}
                    </div>
                    {href && (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        aria-label={`View ${role.title}`}
                        className="shrink-0 hover:opacity-75"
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
        </div>

        <div className="subtle-surface rounded-xl p-3.5">
          <div className="flex items-center gap-1.5 text-xs font-bold mb-2.5">
            <TrendingUp className="h-3.5 w-3.5" style={{ color: "var(--accent)" }} />
            Public Salary &amp; Market References
          </div>

          {!snap || snap.salary_references.length === 0 ? (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              {extracted.job_title
                ? "No public salary benchmark links surfaced for this role title."
                : "No role title extracted to look up public salary benchmarks."}
            </p>
          ) : (
            <div className="space-y-1.5">
              {snap.salary_references.map((ref, idx) => {
                const href = safeHref(ref.url);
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
                        <span className="line-clamp-1">{ref.title}</span>
                        <ExternalLink className="h-3 w-3 shrink-0" />
                      </a>
                    ) : (
                      <div className="font-medium line-clamp-1">{ref.title}</div>
                    )}
                    {ref.snippet && (
                      <p className="text-[11px] line-clamp-2 mt-0.5" style={{ color: "var(--text-muted)" }}>
                        {ref.snippet}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
