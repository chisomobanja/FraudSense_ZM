import { useState } from "react";
import { leadsApi } from "../services/api";
import type {
  LeadInvestigation, LeadFinding, InputType,
  FindingStatus, TimelineEvent, LeadRiskLevel,
} from "../types";
import { Header } from "../components/Layout/Header";
import {
  Search, Globe, Building2, Phone, Mail, User,
  Shield, AlertTriangle, CheckCircle, Info, XCircle,
  Clock, ArrowRight, ExternalLink, Loader2,
} from "lucide-react";
import clsx from "clsx";

const INPUT_TABS: { type: InputType; label: string; icon: typeof Globe; placeholder: string }[] = [
  { type: "domain", label: "Domain / URL", icon: Globe, placeholder: "example.com or https://..." },
  { type: "company", label: "Company", icon: Building2, placeholder: "Company name..." },
  { type: "phone", label: "Phone", icon: Phone, placeholder: "+260 97X XXX XXX" },
  { type: "email", label: "Email", icon: Mail, placeholder: "email@example.com" },
  { type: "person", label: "Person", icon: User, placeholder: "Full name..." },
];

const STATUS_ICONS: Record<FindingStatus, typeof AlertTriangle> = {
  critical: XCircle,
  warning: AlertTriangle,
  info: Info,
  clean: CheckCircle,
};

const STATUS_COLORS: Record<FindingStatus, string> = {
  critical: "border-fraud/30 bg-fraud/5",
  warning: "border-warning/30 bg-warning/5",
  info: "border-info/30 bg-info/5",
  clean: "border-safe/30 bg-safe/5",
};

const STATUS_TEXT: Record<FindingStatus, string> = {
  critical: "text-fraud",
  warning: "text-warning",
  info: "text-info",
  clean: "text-safe",
};

const STATUS_BG: Record<FindingStatus, string> = {
  critical: "bg-fraud/10 text-fraud border border-fraud/30",
  warning: "bg-warning/10 text-warning border border-warning/30",
  info: "bg-info/10 text-info border border-info/30",
  clean: "bg-safe/10 text-safe border border-safe/30",
};

const RISK_BG: Record<LeadRiskLevel, string> = {
  safe: "bg-safe/10 text-safe border border-safe/30",
  suspicious: "bg-warning/10 text-warning border border-warning/30",
  likely_fraud: "bg-fraud/10 text-fraud border border-fraud/30",
  confirmed_scam: "bg-fraud text-white border border-fraud",
};

export function Leads() {
  const [inputType, setInputType] = useState<InputType>("domain");
  const [inputValue, setInputValue] = useState("");
  const [investigation, setInvestigation] = useState<LeadInvestigation | null>(null);
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<LeadInvestigation[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleInvestigate() {
    if (!inputValue.trim()) return;
    setLoading(true);
    setError(null);
    setInvestigation(null);
    try {
      const res = await leadsApi.investigate(inputType, inputValue.trim());
      setInvestigation(res.data);
      setHistory((prev) => [res.data, ...prev].slice(0, 20));
    } catch (e: any) {
      setError(e?.response?.data?.detail || "Investigation failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  function scoreColor(score: number): string {
    if (score >= 75) return "text-fraud";
    if (score >= 50) return "text-warning";
    if (score >= 25) return "text-warning";
    return "text-safe";
  }

  function scoreBg(score: number): string {
    if (score >= 75) return "bg-fraud";
    if (score >= 50) return "bg-warning";
    if (score >= 25) return "bg-warning";
    return "bg-safe";
  }

  const activeTab = INPUT_TABS.find((t) => t.type === inputType) || INPUT_TABS[0];

  return (
    <div className="fade-in">
      <Header title="Lead Intelligence" subtitle="Deep-dive investigation on any domain, company, phone, email, or person" />

      <div className="flex items-center justify-between mb-6">
        <button
          onClick={() => setShowHistory(!showHistory)}
          className="text-xs text-fraud font-semibold uppercase tracking-wider hover:opacity-80 transition-opacity"
        >
          {showHistory ? "Hide History" : `Show History (${history.length})`}
        </button>
      </div>

      {showHistory && history.length > 0 && (
        <div className="border border-border bg-surface mb-6">
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted px-4 py-3 border-b border-border">
            Recent Investigations
          </p>
          <div className="max-h-60 overflow-y-auto">
            {history.map((h) => (
              <button
                key={h.id}
                onClick={() => setInvestigation(h)}
                className="w-full text-left flex items-center justify-between px-4 py-3 border-b border-border hover:bg-[#F9FAFB] transition-colors"
              >
                <div className="flex items-center gap-3">
                  <span className={clsx("text-[10px] font-bold uppercase tracking-wider px-2 py-0.5", RISK_BG[h.risk_level])}>
                    {h.verdict}
                  </span>
                  <span className="text-sm text-text-primary font-medium">{h.input_value}</span>
                  <span className="text-xs text-text-muted">({h.input_type})</span>
                </div>
                <span className="text-xs text-text-muted">{new Date(h.created_at).toLocaleDateString()}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="border border-border bg-surface mb-6">
        <div className="flex gap-1 p-1 bg-elevated w-fit mb-4">
          {INPUT_TABS.map((tab) => (
            <button
              key={tab.type}
              onClick={() => { setInputType(tab.type); setInvestigation(null); setError(null); }}
              className={clsx(
                "flex items-center gap-2 px-4 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                inputType === tab.type
                  ? "bg-fraud text-white"
                  : "text-text-muted hover:text-text-primary"
              )}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex gap-3">
          <div className="relative flex-1">
            <activeTab.icon className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-text-muted" />
            <input
              type="text"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleInvestigate()}
              placeholder={activeTab.placeholder}
              className="w-full pl-10 pr-4 py-3 bg-elevated text-text-primary text-sm outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted"
            />
          </div>
          <button
            onClick={handleInvestigate}
            disabled={loading || !inputValue.trim()}
            className="flex items-center gap-2 px-6 py-3 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-fraud/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Search className="w-5 h-5" />
            )}
            Investigate
          </button>
        </div>
        {error && (
          <div className="mt-3 flex items-center gap-2 text-sm text-fraud bg-fraud/5 p-3 border border-fraud/30">
            <XCircle className="w-4 h-4 flex-shrink-0" />
            {error}
          </div>
        )}
      </div>

      {investigation && (
        <div className="space-y-6">
          <div className="border border-border bg-surface p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <div className="flex items-center gap-3 mb-2">
                  <span className={clsx("text-xs font-bold uppercase tracking-wider px-3 py-1", RISK_BG[investigation.risk_level])}>
                    {investigation.verdict}
                  </span>
                  {investigation.input_type === "domain" && (
                    <a
                      href={`https://${investigation.input_value}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-info hover:underline flex items-center gap-1"
                    >
                      <ExternalLink className="w-3 h-3" /> Visit site
                    </a>
                  )}
                </div>
                <h2 className="font-display text-2xl text-text-primary">{investigation.input_value}</h2>
                <p className="text-xs text-text-muted capitalize mt-1">{investigation.input_type} investigation</p>
              </div>

              <div className="text-center">
                <div className={clsx("text-4xl font-bold", scoreColor(investigation.overall_score))}>
                  {investigation.overall_score}%
                </div>
                <div className="text-[10px] text-text-muted uppercase tracking-wider mt-1">Confidence</div>
                <div className="w-24 h-1.5 bg-elevated rounded-full mt-2 mx-auto overflow-hidden">
                  <div
                    className={clsx("h-full rounded-full transition-all", scoreBg(investigation.overall_score))}
                    style={{ width: `${investigation.overall_score}%` }}
                  />
                </div>
              </div>
            </div>

            {investigation.summary && (
              <div className="bg-elevated px-3 py-2 text-sm text-text-secondary">
                {investigation.summary}
              </div>
            )}

            <div className="flex gap-4 mt-4 text-xs font-semibold uppercase tracking-wider">
              <span className="text-fraud">{investigation.critical_count} critical</span>
              <span className="text-warning">{investigation.warning_count} warnings</span>
              <span className="text-info">{investigation.info_count} info</span>
              <span className="text-safe">{investigation.clean_count} clean</span>
            </div>
          </div>

          {investigation.timeline.length > 1 && (
            <div className="border border-border bg-surface p-6">
              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4 flex items-center gap-2">
                <Clock className="w-4 h-4" />
                Timeline
              </p>
              <div className="relative">
                <div className="absolute left-4 top-0 bottom-0 w-px bg-border" />
                <div className="space-y-4">
                  {investigation.timeline.map((event, i) => (
                    <div key={i} className="relative pl-10">
                      <div className={clsx(
                        "absolute left-2.5 w-3 h-3 rounded-full border-2 border-white",
                        event.status === "critical" ? "bg-fraud" :
                        event.status === "warning" ? "bg-warning" :
                        event.status === "clean" ? "bg-safe" : "bg-info"
                      )} />
                      <div className="bg-elevated p-3">
                        <div className="flex items-start justify-between">
                          <div>
                            <p className="text-sm font-semibold text-text-primary">{event.title}</p>
                            {event.description && (
                              <p className="text-xs text-text-muted mt-1">{event.description}</p>
                            )}
                          </div>
                          <span className="text-xs text-text-muted flex-shrink-0 ml-2">
                            {new Date(event.event_date).toLocaleDateString()}
                          </span>
                        </div>
                        <div className="flex gap-2 mt-2">
                          <span className={clsx("text-[10px] font-bold uppercase tracking-wider px-2 py-0.5", STATUS_BG[event.status])}>
                            {event.status}
                          </span>
                          {event.source && (
                            <span className="text-xs text-text-muted">{event.source}</span>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {Object.entries(investigation.grouped_findings).map(([checkType, findings]) => (
              <div key={checkType} className="border border-border bg-surface p-6">
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">
                  {CHECK_LABELS[checkType] || checkType.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                </p>
                <div className="space-y-3">
                  {findings.map((finding) => {
                    const Icon = STATUS_ICONS[finding.status];
                    return (
                      <div
                        key={finding.id}
                        className={clsx("border p-3", STATUS_COLORS[finding.status])}
                      >
                        <div className="flex items-start gap-2">
                          <Icon className={clsx("w-4 h-4 mt-0.5 flex-shrink-0", STATUS_TEXT[finding.status])} />
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-text-primary">{finding.title}</p>
                            {finding.description && (
                              <p className="text-xs text-text-secondary mt-1">{finding.description}</p>
                            )}
                            <div className="flex flex-wrap items-center gap-2 mt-2">
                              {finding.source && (
                                <span className="text-xs text-text-muted">{finding.source}</span>
                              )}
                              {finding.source_url && (
                                <a
                                  href={finding.source_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-xs flex items-center gap-1 text-info hover:underline"
                                >
                                  <ExternalLink className="w-3 h-3" /> View source
                                </a>
                              )}
                              {finding.score_impact !== 0 && (
                                <span className={clsx(
                                  "text-xs font-mono",
                                  finding.score_impact > 0 ? "text-safe" : "text-fraud"
                                )}>
                                  {finding.score_impact > 0 ? "+" : ""}
                                  {(finding.score_impact * 100).toFixed(0)} pts
                                </span>
                              )}
                              {finding.occurred_at && (
                                <span className="text-xs text-text-muted">
                                  {new Date(finding.occurred_at).toLocaleDateString()}
                                </span>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const CHECK_LABELS: Record<string, string> = {
  whois: "Domain Registration (WHOIS)",
  ssl: "SSL Certificate",
  company_registry: "Company Verification",
  email_breach: "Email Breach Database",
  phone_carrier: "Phone Carrier & Scam Reports",
  person_verification: "Person Verification",
  website_reputation: "Website Reputation",
  hosting_intel: "Hosting Intelligence",
};
