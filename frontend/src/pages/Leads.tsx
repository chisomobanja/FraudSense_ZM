import { useState } from "react";
import { leadsApi } from "../services/api";
import type {
  LeadInvestigation, LeadFinding, InputType,
  FindingStatus, TimelineEvent, LeadRiskLevel,
} from "../types";
import { Header } from "../components/Layout/Header";
import { PhoneOtpVerify } from "../components/Leads/PhoneOtpVerify";
import { DeepSearchForm } from "../components/Leads/DeepSearchForm";
import {
  Search, Globe, Building2, Phone, Mail, User,
  Shield, AlertTriangle, CheckCircle, Info, XCircle,
  Clock, ArrowRight, ExternalLink, Loader2, ScanSearch, Upload, X,
} from "lucide-react";
import clsx from "clsx";

type BorrowerDecision = "approve" | "manual_review" | "decline";

interface BorrowerVerification {
  verification_id: string;
  decision: BorrowerDecision;
  risk_score: number;
  identity_confidence: number;
  summary: string | null;
  reasons: string[];
  recommended_controls: string[];
  osint_sources_used: string[];
  known_limitations: string[];
  findings: Array<{
    check_type: string;
    status: FindingStatus;
    title: string;
    description: string | null;
    source: string | null;
  }>;
}

const INPUT_TABS: { type: InputType; label: string; icon: typeof Globe; placeholder: string }[] = [
  { type: "domain", label: "Domain / URL", icon: Globe, placeholder: "example.com or https://..." },
  { type: "company", label: "Company", icon: Building2, placeholder: "Company name..." },
  { type: "phone", label: "Phone", icon: Phone, placeholder: "+260 97X XXX XXX" },
  { type: "email", label: "Email", icon: Mail, placeholder: "email@example.com" },
  { type: "person", label: "Person", icon: User, placeholder: "Full name..." },
  { type: "deep_search", label: "Deep Search", icon: ScanSearch, placeholder: "" },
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

const DECISION_BG: Record<BorrowerDecision, string> = {
  approve: "bg-safe/10 text-safe border border-safe/30",
  manual_review: "bg-warning/10 text-warning border border-warning/30",
  decline: "bg-fraud text-white border border-fraud",
};

const DECISION_LABEL: Record<BorrowerDecision, string> = {
  approve: "Approve",
  manual_review: "Manual Review",
  decline: "Decline",
};

export function Leads() {
  const [mode, setMode] = useState<"lender" | "intel">("lender");
  const [inputType, setInputType] = useState<InputType>("domain");
  const [inputValue, setInputValue] = useState("");
  const [investigation, setInvestigation] = useState<LeadInvestigation | null>(null);
  const [borrowerResult, setBorrowerResult] = useState<BorrowerVerification | null>(null);
  const [borrowerForm, setBorrowerForm] = useState({
    full_name: "",
    phone: "",
    national_id: "",
    email: "",
    employer: "",
    website: "",
    requested_amount: "",
    monthly_income: "",
  });
  const [phoneIdToken, setPhoneIdToken] = useState<string | null>(null);
  const [borrowerPhoto, setBorrowerPhoto] = useState<File | null>(null);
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

  async function handleBorrowerVerify() {
    setLoading(true);
    setError(null);
    setBorrowerResult(null);
    try {
      const payload = Object.fromEntries(
        Object.entries(borrowerForm)
          .map(([key, value]) => [key, value.trim()])
          .filter(([, value]) => value)
      );
      if (phoneIdToken) {
        payload.phone_id_token = phoneIdToken;
      }
      if (borrowerPhoto) {
        payload.photo = borrowerPhoto;
      }
      const res = await leadsApi.verifyBorrower(payload);
      setBorrowerResult(res.data);
    } catch (e: any) {
      setError(e?.response?.data?.detail || "Borrower verification failed. Please try again.");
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
      <Header title="Lender Verification" subtitle="Prevent fake borrowers and scammer applications before loan disbursement" />

      <div className="flex gap-1 p-1 bg-elevated w-fit mb-6">
        <button
          onClick={() => { setMode("lender"); setError(null); }}
          className={clsx(
            "px-4 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
            mode === "lender" ? "bg-fraud text-white" : "text-text-muted hover:text-text-primary"
          )}
        >
          Money Lender Verify
        </button>
        <button
          onClick={() => { setMode("intel"); setError(null); }}
          className={clsx(
            "px-4 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
            mode === "intel" ? "bg-fraud text-white" : "text-text-muted hover:text-text-primary"
          )}
        >
          Deep Intel Lookup
        </button>
      </div>

      {mode === "lender" && (
        <>
          <div className="border border-border bg-surface p-6 mb-6">
            <div className="flex items-start justify-between gap-6 mb-5">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-2">Pre-Disbursement Gate</p>
                <h2 className="font-display text-2xl text-text-primary">Verify borrower reality and scam risk</h2>
                <p className="text-sm text-text-secondary mt-2 max-w-2xl">
                  Uses community scam reports, phone intelligence, identity completeness, email/domain OSINT,
                  website reputation, and affordability signals to recommend approve, manual review, or decline.
                </p>
              </div>
              <Shield className="w-10 h-10 text-fraud shrink-0" />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
              {[
                ["full_name", "Full legal name", "Grace Mwale"],
                ["phone", "Phone number", "+260 97X XXX XXX"],
                ["national_id", "NRC / National ID", "123456/78/9"],
                ["email", "Email", "borrower@example.com"],
                ["employer", "Employer / business", "Copperbelt Traders Ltd"],
                ["website", "Website / domain", "business.co.zm"],
                ["requested_amount", "Requested amount (ZMW)", "2500"],
                ["monthly_income", "Monthly income (ZMW)", "6000"],
              ].map(([key, label, placeholder]) => (
                <label key={key} className="block">
                  <span className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">{label}</span>
                  <input
                    value={borrowerForm[key as keyof typeof borrowerForm]}
                    onChange={(e) => {
                      const value = e.target.value;
                      setBorrowerForm((prev) => ({ ...prev, [key]: value }));
                      if (key === "phone") setPhoneIdToken(null);
                    }}
                    placeholder={placeholder}
                    className="w-full px-3 py-3 bg-elevated text-text-primary text-sm outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted"
                  />
                  {key === "phone" && (
                    <PhoneOtpVerify
                      phone={borrowerForm.phone}
                      verified={Boolean(phoneIdToken)}
                      onVerified={setPhoneIdToken}
                      onReset={() => setPhoneIdToken(null)}
                    />
                  )}
                </label>
              ))}
            </div>

            <div className="flex items-center gap-3 mt-3">
              <label className="flex items-center gap-2 px-4 py-2.5 bg-elevated text-xs text-text-secondary cursor-pointer hover:text-text-primary transition-colors">
                <Upload className="w-4 h-4" />
                {borrowerPhoto ? borrowerPhoto.name : "Attach borrower photo (optional)"}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  disabled={loading}
                  onChange={(e) => setBorrowerPhoto(e.target.files?.[0] || null)}
                />
              </label>
              {borrowerPhoto && !loading && (
                <button onClick={() => setBorrowerPhoto(null)} className="text-text-muted hover:text-fraud transition-colors">
                  <X className="w-4 h-4" />
                </button>
              )}
              <p className="text-xs text-text-muted">Checked against photos from other borrower/deep-search submissions on this platform.</p>
            </div>

            <div className="flex items-center gap-3 mt-5">
              <button
                onClick={handleBorrowerVerify}
                disabled={loading}
                className="flex items-center gap-2 px-6 py-3 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-fraud/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Shield className="w-5 h-5" />}
                Verify Borrower
              </button>
              <p className="text-xs text-text-muted">This is a fraud gate, not a credit bureau decision.</p>
            </div>
          </div>

          {error && (
            <div className="mb-6 flex items-center gap-2 text-sm text-fraud bg-fraud/5 p-3 border border-fraud/30">
              <XCircle className="w-4 h-4 flex-shrink-0" />
              {error}
            </div>
          )}

          {borrowerResult && (
            <div className="space-y-6">
              <div className="border border-border bg-surface p-6">
                <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-6">
                  <div>
                    <span className={clsx("inline-block text-xs font-bold uppercase tracking-wider px-3 py-1 mb-3", DECISION_BG[borrowerResult.decision])}>
                      {DECISION_LABEL[borrowerResult.decision]}
                    </span>
                    <h2 className="font-display text-3xl text-text-primary">Borrower fraud gate result</h2>
                    <p className="text-sm text-text-secondary mt-2 max-w-2xl">
                      {borrowerResult.summary || "FraudSense completed borrower verification using available OSINT and internal intelligence."}
                    </p>
                  </div>
                  <div className="grid grid-cols-2 gap-3 min-w-[260px]">
                    <div className="bg-elevated p-4">
                      <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Risk Score</p>
                      <p className={clsx("text-3xl font-bold mt-1", scoreColor(borrowerResult.risk_score))}>{borrowerResult.risk_score}%</p>
                    </div>
                    <div className="bg-elevated p-4">
                      <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Identity Confidence</p>
                      <p className="text-3xl font-bold mt-1 text-info">{borrowerResult.identity_confidence}%</p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="border border-border bg-surface p-5">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">Decision Reasons</p>
                  <div className="space-y-2">
                    {borrowerResult.reasons.map((reason, i) => (
                      <p key={i} className="text-sm text-text-secondary bg-elevated px-3 py-2">{reason}</p>
                    ))}
                  </div>
                </div>
                <div className="border border-border bg-surface p-5">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">Recommended Controls</p>
                  <div className="space-y-2">
                    {borrowerResult.recommended_controls.map((control, i) => (
                      <p key={i} className="text-sm text-text-secondary bg-elevated px-3 py-2">{control}</p>
                    ))}
                  </div>
                </div>
                <div className="border border-border bg-surface p-5">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">OSINT Sources Used</p>
                  <div className="flex flex-wrap gap-2">
                    {borrowerResult.osint_sources_used.map((source) => (
                      <span key={source} className="text-xs text-text-secondary bg-elevated border border-border px-2 py-1">{source}</span>
                    ))}
                  </div>
                </div>
              </div>

              <div className="border border-border bg-surface p-5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">Evidence</p>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                  {borrowerResult.findings.map((finding, i) => {
                    const Icon = STATUS_ICONS[finding.status];
                    return (
                      <div key={`${finding.check_type}-${i}`} className={clsx("border p-3", STATUS_COLORS[finding.status])}>
                        <div className="flex items-start gap-2">
                          <Icon className={clsx("w-4 h-4 mt-0.5 shrink-0", STATUS_TEXT[finding.status])} />
                          <div>
                            <p className="text-sm font-medium text-text-primary">{finding.title}</p>
                            {finding.description && <p className="text-xs text-text-secondary mt-1">{finding.description}</p>}
                            {finding.source && <p className="text-xs text-text-muted mt-2">{finding.source}</p>}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {borrowerResult.known_limitations.length > 0 && (
                <div className="border border-warning/30 bg-warning/5 p-5">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-warning mb-4">
                    What this check does NOT verify
                  </p>
                  <div className="space-y-2">
                    {borrowerResult.known_limitations.map((limitation, i) => (
                      <p key={i} className="text-xs text-text-secondary flex items-start gap-2">
                        <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-warning" />
                        {limitation}
                      </p>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {mode === "intel" && (
        <>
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

        {inputType === "deep_search" ? (
          <DeepSearchForm
            loading={loading}
            setLoading={setLoading}
            onError={setError}
            onResult={(inv) => setInvestigation(inv)}
          />
        ) : (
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
        )}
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
                  {investigation.input_type === "deep_search" && investigation.status && investigation.status !== "completed" && (
                    <span className={clsx(
                      "flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider px-3 py-1",
                      investigation.status === "failed" ? "bg-fraud text-white" :
                      investigation.status === "partial" ? "bg-warning/10 text-warning border border-warning/30" :
                      "bg-info/10 text-info border border-info/30"
                    )}>
                      {(investigation.status === "pending" || investigation.status === "running") && (
                        <Loader2 className="w-3 h-3 animate-spin" />
                      )}
                      {investigation.status}
                    </span>
                  )}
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

            {investigation.error_message && (
              <div className="mt-3 flex items-start gap-2 text-sm text-warning bg-warning/5 p-3 border border-warning/30">
                <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                {investigation.error_message}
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

          {investigation.known_limitations && investigation.known_limitations.length > 0 && (
            <div className="border border-warning/30 bg-warning/5 p-5">
              <p className="text-[10px] font-bold uppercase tracking-widest text-warning mb-4">
                What this check does NOT verify
              </p>
              <div className="space-y-2">
                {investigation.known_limitations.map((limitation, i) => (
                  <p key={i} className="text-xs text-text-secondary flex items-start gap-2">
                    <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-warning" />
                    {limitation}
                  </p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
        </>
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
  osint_aggregation: "OSINT Aggregation (SpiderFoot)",
  photo_reuse: "Photo Similarity (self-hosted)",
};
