import { useState } from "react";
import { leadsApi } from "../services/api";
import type {
  LeadInvestigation, LeadFinding, InputType,
  FindingStatus, TimelineEvent, LeadRiskLevel,
} from "../types";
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
  critical: "text-red-500 bg-red-50 border-red-200",
  warning: "text-amber-500 bg-amber-50 border-amber-200",
  info: "text-blue-500 bg-blue-50 border-blue-200",
  clean: "text-green-500 bg-green-50 border-green-200",
};

const STATUS_BG: Record<FindingStatus, string> = {
  critical: "bg-red-100 text-red-800",
  warning: "bg-amber-100 text-amber-800",
  info: "bg-blue-100 text-blue-800",
  clean: "bg-green-100 text-green-800",
};

const RISK_COLORS: Record<LeadRiskLevel, string> = {
  safe: "text-green-600",
  suspicious: "text-amber-600",
  likely_fraud: "text-orange-600",
  confirmed_scam: "text-red-600",
};

const RISK_BG: Record<LeadRiskLevel, string> = {
  safe: "bg-green-100 text-green-800 border-green-200",
  suspicious: "bg-amber-100 text-amber-800 border-amber-200",
  likely_fraud: "bg-orange-100 text-orange-800 border-orange-200",
  confirmed_scam: "bg-red-100 text-red-800 border-red-200",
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
    if (score >= 75) return "text-red-500";
    if (score >= 50) return "text-amber-500";
    if (score >= 25) return "text-orange-500";
    return "text-green-500";
  }

  function scoreBg(score: number): string {
    if (score >= 75) return "bg-red-500";
    if (score >= 50) return "bg-amber-500";
    if (score >= 25) return "bg-orange-500";
    return "bg-green-500";
  }

  const activeTab = INPUT_TABS.find((t) => t.type === inputType) || INPUT_TABS[0];

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Lead Intelligence</h1>
            <p className="mt-1 text-sm text-gray-500">
              Deep-dive investigation on any domain, company, phone, email, or person
            </p>
          </div>
          <button
            onClick={() => setShowHistory(!showHistory)}
            className="text-sm text-indigo-600 hover:text-indigo-800"
          >
            {showHistory ? "Hide History" : `Show History (${history.length})`}
          </button>
        </div>

        {showHistory && history.length > 0 && (
          <div className="mb-8 bg-white rounded-xl shadow-sm border border-gray-200 p-4">
            <h2 className="text-sm font-semibold text-gray-700 mb-3">Recent Investigations</h2>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {history.map((h) => (
                <button
                  key={h.id}
                  onClick={() => setInvestigation(h)}
                  className="w-full text-left flex items-center justify-between p-2 rounded-lg hover:bg-gray-50 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <span className={clsx("text-xs font-bold px-2 py-0.5 rounded", RISK_BG[h.risk_level])}>
                      {h.verdict}
                    </span>
                    <span className="text-sm font-medium text-gray-700">{h.input_value}</span>
                    <span className="text-xs text-gray-400">({h.input_type})</span>
                  </div>
                  <span className="text-xs text-gray-400">{new Date(h.created_at).toLocaleDateString()}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-8">
          <div className="flex gap-1 mb-4 p-1 bg-gray-100 rounded-lg w-fit">
            {INPUT_TABS.map((tab) => (
              <button
                key={tab.type}
                onClick={() => { setInputType(tab.type); setInvestigation(null); setError(null); }}
                className={clsx(
                  "flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-all",
                  inputType === tab.type
                    ? "bg-white text-indigo-700 shadow-sm"
                    : "text-gray-500 hover:text-gray-700"
                )}
              >
                <tab.icon className="w-4 h-4" />
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex gap-3">
            <div className="relative flex-1">
              <activeTab.icon className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleInvestigate()}
                placeholder={activeTab.placeholder}
                className="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 text-sm"
              />
            </div>
            <button
              onClick={handleInvestigate}
              disabled={loading || !inputValue.trim()}
              className="flex items-center gap-2 px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed font-medium transition-colors"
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
            <div className="mt-3 flex items-center gap-2 text-sm text-red-600 bg-red-50 p-3 rounded-lg">
              <XCircle className="w-4 h-4 flex-shrink-0" />
              {error}
            </div>
          )}
        </div>

        {investigation && (
          <div className="space-y-6">
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <div className="flex items-center gap-3 mb-2">
                    <span className={clsx("text-lg font-bold px-3 py-1 rounded-lg border", RISK_BG[investigation.risk_level])}>
                      {investigation.verdict}
                    </span>
                    {investigation.input_type === "domain" && (
                      <a
                        href={`https://${investigation.input_value}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-indigo-600 hover:text-indigo-800 text-sm flex items-center gap-1"
                      >
                        <ExternalLink className="w-3 h-3" /> Visit site
                      </a>
                    )}
                  </div>
                  <h2 className="text-xl font-bold text-gray-900">{investigation.input_value}</h2>
                  <p className="text-sm text-gray-500 capitalize mt-1">{investigation.input_type} investigation</p>
                </div>

                <div className="text-center">
                  <div className={clsx("text-4xl font-bold", scoreColor(investigation.overall_score))}>
                    {investigation.overall_score}%
                  </div>
                  <div className="text-xs text-gray-500 mt-1">Confidence</div>
                  <div className="w-24 h-1.5 bg-gray-200 rounded-full mt-2 mx-auto overflow-hidden">
                    <div
                      className={clsx("h-full rounded-full transition-all", scoreBg(investigation.overall_score))}
                      style={{ width: `${investigation.overall_score}%` }}
                    />
                  </div>
                </div>
              </div>

              {investigation.summary && (
                <div className="bg-gray-50 rounded-lg p-3 text-sm text-gray-700">
                  {investigation.summary}
                </div>
              )}

              <div className="flex gap-4 mt-4 text-sm">
                <span className="text-red-600 font-medium">{investigation.critical_count} critical</span>
                <span className="text-amber-600 font-medium">{investigation.warning_count} warnings</span>
                <span className="text-blue-600 font-medium">{investigation.info_count} info</span>
                <span className="text-green-600 font-medium">{investigation.clean_count} clean</span>
              </div>
            </div>

            {investigation.timeline.length > 1 && (
              <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
                <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                  <Clock className="w-5 h-5 text-gray-500" />
                  Timeline
                </h2>
                <div className="relative">
                  <div className="absolute left-4 top-0 bottom-0 w-0.5 bg-gray-200" />
                  <div className="space-y-4">
                    {investigation.timeline.map((event, i) => (
                      <div key={i} className="relative pl-10">
                        <div className={clsx(
                          "absolute left-2.5 w-3 h-3 rounded-full border-2 border-white shadow-sm",
                          event.status === "critical" ? "bg-red-500" :
                          event.status === "warning" ? "bg-amber-500" :
                          event.status === "clean" ? "bg-green-500" : "bg-blue-500"
                        )} />
                        <div className="bg-gray-50 rounded-lg p-3">
                          <div className="flex items-start justify-between">
                            <div>
                              <p className="text-sm font-medium text-gray-900">{event.title}</p>
                              {event.description && (
                                <p className="text-xs text-gray-500 mt-1">{event.description}</p>
                              )}
                            </div>
                            <span className="text-xs text-gray-400 flex-shrink-0 ml-2">
                              {new Date(event.event_date).toLocaleDateString()}
                            </span>
                          </div>
                          <div className="flex gap-2 mt-2">
                            <span className={clsx("text-xs px-2 py-0.5 rounded-full font-medium", STATUS_BG[event.status])}>
                              {event.status}
                            </span>
                            {event.source && (
                              <span className="text-xs text-gray-400">{event.source}</span>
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
                <div key={checkType} className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
                  <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider mb-4">
                    {CHECK_LABELS[checkType] || checkType.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                  </h3>
                  <div className="space-y-3">
                    {findings.map((finding) => {
                      const Icon = STATUS_ICONS[finding.status];
                      return (
                        <div
                          key={finding.id}
                          className={clsx("border rounded-lg p-3", STATUS_COLORS[finding.status])}
                        >
                          <div className="flex items-start gap-2">
                            <Icon className="w-4 h-4 mt-0.5 flex-shrink-0" />
                            <div className="flex-1 min-w-0">
                              <p className="text-sm font-medium">{finding.title}</p>
                              {finding.description && (
                                <p className="text-xs mt-1 opacity-80">{finding.description}</p>
                              )}
                              <div className="flex flex-wrap items-center gap-2 mt-2">
                                {finding.source && (
                                  <span className="text-xs opacity-60">{finding.source}</span>
                                )}
                                {finding.source_url && (
                                  <a
                                    href={finding.source_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="text-xs flex items-center gap-1 opacity-60 hover:opacity-100"
                                  >
                                    <ExternalLink className="w-3 h-3" /> View source
                                  </a>
                                )}
                                {finding.score_impact !== 0 && (
                                  <span className={clsx(
                                    "text-xs font-mono",
                                    finding.score_impact > 0 ? "text-green-600" : "text-red-600"
                                  )}>
                                    {finding.score_impact > 0 ? "+" : ""}
                                    {(finding.score_impact * 100).toFixed(0)} pts
                                  </span>
                                )}
                                {finding.occurred_at && (
                                  <span className="text-xs opacity-60">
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
