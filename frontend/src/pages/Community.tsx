import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Search, Shield, AlertTriangle, CheckCircle, Upload,
  ChevronDown, ChevronUp, ExternalLink, Copy, Check,
  Zap, Database, Globe, Building2, Smartphone, CreditCard, Network,
} from "lucide-react";
import axios from "axios";
import { useAuth } from "../context/AuthContext";

const BASE = import.meta.env.VITE_API_URL || "";
const api = axios.create({ baseURL: `${BASE}/api/v1` });

interface ScamReport {
  id: string;
  phone_number: string;
  category: string;
  description: string;
  evidence_urls: string[] | null;
  evidence_description: string | null;
  status: "pending" | "verified" | "rejected";
  upvotes: number;
  created_at: string;
}

interface LookupResult {
  phone_number: string;
  report_count: number;
  verified_count: number;
  confidence_score: number;
  risk_level: "clean" | "low" | "medium" | "high";
  categories: string[];
  reports: ScamReport[];
}

interface Stats {
  total_reports: number;
  verified_reports: number;
  pending_reports: number;
  unique_numbers_reported: number;
  unique_numbers_verified: number;
}

const CATEGORIES = [
  { value: "mobile_money_fraud", label: "Mobile Money Fraud" },
  { value: "impersonation", label: "Impersonation" },
  { value: "phishing", label: "Phishing" },
  { value: "investment_scam", label: "Investment Scam" },
  { value: "loan_fraud", label: "Loan Fraud" },
  { value: "other", label: "Other" },
];

const TIERS = [
  {
    name: "Free",
    price: "$0",
    limit: "100 lookups/day",
    features: ["REST API access", "JSON response", "Community reports", "Basic risk score"],
    highlight: false,
    tier: "free",
  },
  {
    name: "Starter",
    price: "$99/mo",
    limit: "10,000 lookups/day",
    features: ["Everything in Free", "Confidence scoring", "Category breakdown", "Email support"],
    highlight: false,
    tier: "starter",
  },
  {
    name: "Business",
    price: "$499/mo",
    limit: "100,000 lookups/day",
    features: ["Everything in Starter", "Bulk CSV lookup", "Webhook alerts", "Priority support", "SLA guarantee"],
    highlight: true,
    tier: "business",
  },
  {
    name: "Enterprise",
    price: "Custom",
    limit: "Unlimited",
    features: ["Everything in Business", "Whitelabel option", "Custom integrations", "Dedicated account manager", "On-premise option"],
    highlight: false,
    tier: "enterprise",
  },
];

function RiskBadge({ level }: { level: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    clean: { label: "CLEAN", cls: "bg-safe/10 text-safe border border-safe/30" },
    low: { label: "LOW RISK", cls: "bg-warning/10 text-warning border border-warning/30" },
    medium: { label: "MEDIUM RISK", cls: "bg-warning/20 text-warning border border-warning/50" },
    high: { label: "HIGH RISK", cls: "bg-fraud/10 text-fraud border border-fraud/30" },
  };
  const { label, cls } = map[level] ?? map.clean;
  return (
    <span className={`inline-block px-3 py-1 text-xs font-bold tracking-widest uppercase ${cls}`}>
      {label}
    </span>
  );
}

function CategoryLabel({ cat }: { cat: string }) {
  return (
    <span className="inline-block px-2 py-0.5 text-[11px] font-medium bg-elevated text-text-secondary border border-border mr-1.5 mb-1">
      {CATEGORIES.find((c) => c.value === cat)?.label ?? cat}
    </span>
  );
}

export function Community() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<LookupResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [stats, setStats] = useState<Stats | null>(null);
  const [recentReports, setRecentReports] = useState<ScamReport[]>([]);
  const [showSubmit, setShowSubmit] = useState(false);
  const [showApiForm, setShowApiForm] = useState(false);
  const [expandedReport, setExpandedReport] = useState<string | null>(null);

  const [form, setForm] = useState({ phone_number: "", category: "mobile_money_fraud", description: "", reporter_email: "", evidence_description: "" });
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [lastReportId, setLastReportId] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const [apiForm, setApiForm] = useState({ name: "", email: "", tier: "free" });
  const [apiKeyResult, setApiKeyResult] = useState<{ raw_key: string; tier: string; daily_limit: number } | null>(null);
  const [keyCopied, setKeyCopied] = useState(false);
  const [creatingKey, setCreatingKey] = useState(false);

  useEffect(() => {
    api.get("/community/stats").then((r) => setStats(r.data)).catch(() => {});
    api.get("/community/reports?limit=10").then((r) => setRecentReports(r.data)).catch(() => {});
  }, []);

  async function handleLookup(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const r = await api.get(`/community/lookup/${encodeURIComponent(query.trim())}`);
      setResult(r.data);
    } catch {
      setError("Lookup failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.phone_number || !form.description) return;
    setSubmitting(true);
    try {
      const r = await api.post("/community/reports", form);
      setLastReportId(r.data.id);
      if (uploadFile) {
        setUploading(true);
        const fd = new FormData();
        fd.append("file", uploadFile);
        await api.post(`/community/reports/${r.data.id}/upload`, fd, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        setUploading(false);
      }
      setSubmitSuccess(true);
      setForm({ phone_number: "", category: "mobile_money_fraud", description: "", reporter_email: "", evidence_description: "" });
      setUploadFile(null);
      api.get("/community/reports?limit=10").then((res) => setRecentReports(res.data)).catch(() => {});
    } catch {
      alert("Submission failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleUpvote(id: string) {
    await api.post(`/community/reports/${id}/upvote`);
    if (result) {
      setResult({
        ...result,
        reports: result.reports.map((r) =>
          r.id === id ? { ...r, upvotes: r.upvotes + 1 } : r
        ),
      });
    }
  }

  async function handleCreateKey(e: React.FormEvent) {
    e.preventDefault();
    setCreatingKey(true);
    try {
      const r = await api.post("/community/keys", apiForm);
      setApiKeyResult(r.data);
    } catch {
      alert("Failed to create API key.");
    } finally {
      setCreatingKey(false);
    }
  }

  function copyKey(key: string) {
    navigator.clipboard.writeText(key);
    setKeyCopied(true);
    setTimeout(() => setKeyCopied(false), 2000);
  }

  return (
    <div className="min-h-screen bg-black text-text-primary font-sans">

      {/* ── Navigation ──────────────────────────────────────────── */}
      <header className="border-b border-border bg-surface sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-fraud flex items-center justify-center">
              <Shield size={16} className="text-white" />
            </div>
            <span className="font-display text-white text-xl tracking-wide">
              FRAUD<span className="text-fraud">SENSE</span>
            </span>
          </div>
          <nav className="hidden md:flex items-center gap-6">
            <a href="#platform" className="text-sm text-text-secondary hover:text-white transition-colors">Platform</a>
            <a href="#solutions" className="text-sm text-text-secondary hover:text-white transition-colors">Solutions</a>
            <a href="#lookup" className="text-sm text-text-secondary hover:text-white transition-colors">Free Lookup</a>
            <a href="#api" className="text-sm text-text-secondary hover:text-white transition-colors">API</a>
            {user ? (
              <button
                onClick={() => navigate("/")}
                className="px-4 py-2 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
              >
                Go to Platform →
              </button>
            ) : (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => navigate("/login")}
                  className="px-4 py-2 border border-border text-text-secondary text-sm font-medium hover:text-white hover:border-white transition-colors"
                >
                  Sign In
                </button>
                <button
                  onClick={() => navigate("/login")}
                  className="px-4 py-2 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
                >
                  Request Access
                </button>
              </div>
            )}
          </nav>
        </div>
      </header>

      {/* ── Hero ────────────────────────────────────────────────── */}
      <section className="bg-surface border-b border-border">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-4">
            Fraud Intelligence Platform
          </p>
          <h1 className="font-display text-5xl text-white mb-5 leading-tight max-w-3xl">
            Protecting African Finance<br />from Fraud — in Real Time
          </h1>
          <p className="text-text-secondary text-lg mb-10 max-w-2xl leading-relaxed">
            FraudSense gives banks, fintechs, and mobile money operators real-time fraud detection,
            sub-second ML scoring, and a community intelligence database — built for African financial markets.
          </p>
          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => navigate("/login")}
              className="px-6 py-3 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
            >
              Request a Demo
            </button>
            <a
              href="#lookup"
              className="px-6 py-3 border border-border text-text-secondary text-sm font-medium hover:text-white hover:border-white transition-colors"
            >
              Try Free Lookup
            </a>
          </div>
        </div>
      </section>

      {/* ── Platform Overview ──────────────────────────────────── */}
      <section id="platform" className="border-b border-border">
        <div className="max-w-6xl mx-auto px-6 py-16">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">What We Build</p>
          <h2 className="font-display text-3xl text-white mb-10">
            One platform. Three layers of protection.
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-px bg-border">
            {[
              {
                icon: <Zap size={20} className="text-fraud" />,
                title: "Detection Engine",
                description:
                  "Real-time ML fraud scoring using an ensemble of XGBoost, Isolation Forest, behavioral profiling, velocity rules, and graph analytics. Sub-100ms decision latency for every transaction.",
                tag: "For financial institutions",
              },
              {
                icon: <Database size={20} className="text-fraud" />,
                title: "Community Intelligence DB",
                description:
                  "A crowdsourced and analyst-verified database of fraud phone numbers, accounts, and entities across Zambia. Open for public lookup. Continuously updated.",
                tag: "Free public access",
              },
              {
                icon: <Globe size={20} className="text-fraud" />,
                title: "Business API",
                description:
                  "REST API for integrating real-time fraud lookup directly into your mobile money app, KYC workflow, or lending platform. Trusted by fintechs and telecoms across the region.",
                tag: "For developers",
              },
            ].map((item) => (
              <div key={item.title} className="bg-surface p-7">
                <div className="mb-4">{item.icon}</div>
                <h3 className="font-display text-lg text-white mb-2">{item.title}</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-4">{item.description}</p>
                <span className="text-[11px] font-bold uppercase tracking-widest text-text-muted">{item.tag}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Who We Serve ───────────────────────────────────────── */}
      <section id="solutions" className="border-b border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-16">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">Solutions</p>
          <h2 className="font-display text-3xl text-white mb-10">Built for every institution handling money</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { icon: <Building2 size={22} className="text-fraud" />, label: "Commercial Banks", desc: "Transaction monitoring, AML signal enrichment, case management." },
              { icon: <Smartphone size={22} className="text-fraud" />, label: "Mobile Money Operators", desc: "Real-time SIM swap detection, velocity controls, mule network mapping." },
              { icon: <CreditCard size={22} className="text-fraud" />, label: "Fintechs & Lenders", desc: "KYC fraud screening, synthetic identity detection, instant risk scores." },
              { icon: <Network size={22} className="text-fraud" />, label: "Payment Processors", desc: "Bulk transaction screening, pattern detection, regulatory reporting." },
            ].map((item) => (
              <div key={item.label} className="bg-elevated border border-border p-5">
                <div className="mb-3">{item.icon}</div>
                <p className="font-semibold text-white text-sm mb-2">{item.label}</p>
                <p className="text-text-muted text-xs leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Community Stats bar ─────────────────────────────────── */}
      {stats && (
        <div className="border-b border-border bg-elevated">
          <div className="max-w-6xl mx-auto px-6 py-5 flex flex-wrap gap-10">
            <div>
              <p className="font-display text-2xl text-white">{stats.total_reports.toLocaleString()}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Community Submissions</p>
            </div>
            <div>
              <p className="font-display text-2xl text-safe">{stats.verified_reports.toLocaleString()}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Verified Reports</p>
            </div>
            <div>
              <p className="font-display text-2xl text-white">{stats.unique_numbers_reported?.toLocaleString() ?? "—"}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Unique Numbers Flagged</p>
            </div>
            <div>
              <p className="font-display text-2xl text-white">{stats.pending_reports.toLocaleString()}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Pending Review</p>
            </div>
          </div>
        </div>
      )}

      {/* ── Free Lookup Tool (SEO anchor) ───────────────────────── */}
      <section id="lookup" className="border-b border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-14">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">Free Community Tool</p>
          <h2 className="font-display text-3xl text-white mb-3 leading-tight">
            Check Any Zambia Phone Number for Fraud
          </h2>
          <p className="text-text-secondary text-base mb-8 max-w-xl">
            Search our verified database of scam numbers reported across Zambia and the region.
            Used to catch mobile money fraud, impersonation calls, and investment scams.
            Free — no account required.
          </p>

          <form onSubmit={handleLookup} className="flex gap-3 max-w-xl">
            <div className="flex-1 flex items-center bg-elevated border border-border focus-within:border-fraud transition-colors">
              <Search size={16} className="text-text-muted ml-4 shrink-0" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="+260 97X XXX XXX"
                className="flex-1 bg-transparent px-3 py-3 text-white placeholder-text-muted outline-none text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="px-6 py-3 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors disabled:opacity-50"
            >
              {loading ? "Searching..." : "Lookup"}
            </button>
          </form>

          {error && <p className="text-fraud text-sm mt-3">{error}</p>}
        </div>
      </section>

      {/* ── Lookup Result ───────────────────────────────────────── */}
      {result && (
        <section className="max-w-6xl mx-auto px-6 py-8">
          <div className="bg-surface border border-border p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <p className="text-text-muted text-xs uppercase tracking-wider mb-1">Results for</p>
                <p className="font-display text-2xl text-white">{result.phone_number}</p>
              </div>
              <RiskBadge level={result.risk_level} />
            </div>

            <div className="grid grid-cols-4 gap-4 mb-5 py-4 border-y border-border">
              <div>
                <p className="font-display text-xl text-white">{result.report_count}</p>
                <p className="text-text-muted text-xs mt-0.5">Reports</p>
              </div>
              <div>
                <p className="font-display text-xl text-safe">{result.verified_count}</p>
                <p className="text-text-muted text-xs mt-0.5">Verified</p>
              </div>
              <div>
                <p className="font-display text-xl text-white">{(result.confidence_score * 100).toFixed(0)}%</p>
                <p className="text-text-muted text-xs mt-0.5">Confidence</p>
              </div>
              <div>
                <p className="font-display text-xl text-white">{result.categories.length}</p>
                <p className="text-text-muted text-xs mt-0.5">Categories</p>
              </div>
            </div>

            {result.categories.length > 0 && (
              <div className="mb-5">
                {result.categories.map((c) => <CategoryLabel key={c} cat={c} />)}
              </div>
            )}

            {result.report_count === 0 ? (
              <div className="flex items-center gap-3 py-6 text-safe">
                <CheckCircle size={20} />
                <p className="text-sm">No reports found for this number. It appears clean.</p>
              </div>
            ) : (
              <div className="space-y-3">
                <p className="text-text-muted text-xs uppercase tracking-wider font-semibold">Reports</p>
                {result.reports.map((report) => (
                  <div key={report.id} className="bg-elevated border border-border p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <CategoryLabel cat={report.category} />
                          {report.status === "verified" && (
                            <span className="text-[11px] font-bold text-safe uppercase tracking-wider">✓ Verified</span>
                          )}
                        </div>
                        <p className="text-text-secondary text-sm leading-relaxed">
                          {expandedReport === report.id
                            ? report.description
                            : report.description.slice(0, 120) + (report.description.length > 120 ? "..." : "")}
                        </p>
                        {report.description.length > 120 && (
                          <button
                            onClick={() => setExpandedReport(expandedReport === report.id ? null : report.id)}
                            className="text-xs text-text-muted hover:text-white mt-1 flex items-center gap-1"
                          >
                            {expandedReport === report.id ? <><ChevronUp size={12} /> Less</> : <><ChevronDown size={12} /> More</>}
                          </button>
                        )}
                        {report.evidence_urls && report.evidence_urls.length > 0 && (
                          <div className="flex gap-2 mt-2">
                            {report.evidence_urls.map((url, i) => (
                              <a
                                key={i}
                                href={`${BASE}${url}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-xs text-info hover:underline flex items-center gap-1"
                              >
                                <ExternalLink size={11} /> Evidence {i + 1}
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                      <div className="text-right ml-4 shrink-0">
                        <p className="text-text-muted text-[11px]">{new Date(report.created_at).toLocaleDateString()}</p>
                        <button
                          onClick={() => handleUpvote(report.id)}
                          className="mt-2 text-xs text-text-muted hover:text-warning flex items-center gap-1 ml-auto"
                        >
                          ▲ {report.upvotes}
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <button
              onClick={() => { setShowSubmit(true); setForm((f) => ({ ...f, phone_number: result.phone_number })); }}
              className="mt-4 text-sm text-fraud hover:text-fraud/80 font-medium"
            >
              + Add a report for this number
            </button>
          </div>
        </section>
      )}

      {/* ── Submit Report ───────────────────────────────────────── */}
      <section id="submit" className="border-t border-border">
        <div className="max-w-6xl mx-auto px-6 py-12">
          <div className="flex items-center justify-between mb-6">
            <div>
              <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-1">Community Reporting</p>
              <h2 className="font-display text-2xl text-white">Report a Scam Number</h2>
              <p className="text-text-secondary text-sm mt-1 max-w-xl">
                Help protect others by reporting phone numbers used in scams. All submissions are reviewed before being published.
              </p>
            </div>
            <button
              onClick={() => setShowSubmit(!showSubmit)}
              className="px-4 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors shrink-0"
            >
              {showSubmit ? "Cancel" : "+ Submit Report"}
            </button>
          </div>

          {showSubmit && !submitSuccess && (
            <form onSubmit={handleSubmit} className="bg-surface border border-border p-6 mb-8">
              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Phone Number *</label>
                  <input
                    required
                    value={form.phone_number}
                    onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                    placeholder="+260 97X XXX XXX"
                    className="w-full bg-elevated border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Category *</label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="w-full bg-elevated border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="mb-4">
                <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">What happened? *</label>
                <textarea
                  required
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  rows={4}
                  placeholder="Describe the scam in detail. Include dates, amounts, and how you were contacted."
                  className="w-full bg-elevated border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors resize-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Your Email (optional)</label>
                  <input
                    type="email"
                    value={form.reporter_email}
                    onChange={(e) => setForm({ ...form, reporter_email: e.target.value })}
                    placeholder="for follow-up only, not published"
                    className="w-full bg-elevated border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Upload Evidence (optional)</label>
                  <label className="flex items-center gap-2 w-full bg-elevated border border-border px-3 py-2.5 text-text-muted text-sm cursor-pointer hover:border-fraud transition-colors">
                    <Upload size={14} />
                    {uploadFile ? uploadFile.name : "Screenshot or PDF (max 10MB)"}
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp,application/pdf"
                      className="hidden"
                      onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                    />
                  </label>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting || uploading}
                className="px-6 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors disabled:opacity-50"
              >
                {submitting ? "Submitting..." : uploading ? "Uploading evidence..." : "Submit Report"}
              </button>
            </form>
          )}

          {submitSuccess && (
            <div className="bg-safe/10 border border-safe/30 p-5 mb-8 flex items-start gap-3">
              <CheckCircle size={18} className="text-safe shrink-0 mt-0.5" />
              <div>
                <p className="text-safe font-semibold text-sm">Report submitted successfully</p>
                <p className="text-text-secondary text-sm mt-1">
                  Thank you. Your report is under review and will be published once verified. Report ID:{" "}
                  <span className="font-mono text-text-primary">{lastReportId.slice(0, 8)}</span>
                </p>
                <button onClick={() => { setSubmitSuccess(false); setShowSubmit(false); }} className="text-xs text-text-muted hover:text-white mt-2">
                  Close
                </button>
              </div>
            </div>
          )}

          {recentReports.length > 0 && (
            <div>
              <p className="text-text-muted text-xs uppercase tracking-wider font-semibold mb-3">Recent Community Reports</p>
              <div className="border border-border">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border bg-elevated">
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Phone</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Category</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Status</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Date</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Upvotes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentReports.map((r) => (
                      <tr key={r.id} className="border-b border-border last:border-0 hover:bg-elevated/40 transition-colors">
                        <td className="px-4 py-3 font-mono text-white text-xs">{r.phone_number}</td>
                        <td className="px-4 py-3">
                          <CategoryLabel cat={r.category} />
                        </td>
                        <td className="px-4 py-3">
                          {r.status === "verified" ? (
                            <span className="text-safe text-xs font-bold">✓ Verified</span>
                          ) : (
                            <span className="text-text-muted text-xs">Pending</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-text-muted text-xs">{new Date(r.created_at).toLocaleDateString()}</td>
                        <td className="px-4 py-3 text-text-muted text-xs">{r.upvotes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* ── Business API ────────────────────────────────────────── */}
      <section id="api" className="border-t border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-16">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">For Businesses</p>
          <h2 className="font-display text-3xl text-white mb-3">Integrate fraud intelligence via API</h2>
          <p className="text-text-secondary text-base mb-12 max-w-2xl">
            Add real-time fraud number lookup to your mobile money app, lending platform, or KYC flow
            with a single API call.
          </p>

          <div className="grid grid-cols-4 gap-4 mb-12">
            {TIERS.map((t) => (
              <div
                key={t.name}
                className={`border p-5 ${t.highlight ? "border-fraud bg-fraud/5" : "border-border bg-elevated"}`}
              >
                {t.highlight && (
                  <p className="text-fraud text-[10px] font-bold uppercase tracking-widest mb-2">Most Popular</p>
                )}
                <p className="font-display text-xl text-white mb-1">{t.name}</p>
                <p className="font-display text-2xl text-white mb-1">{t.price}</p>
                <p className="text-text-muted text-xs mb-4">{t.limit}</p>
                <ul className="space-y-1.5 mb-5">
                  {t.features.map((f) => (
                    <li key={f} className="flex items-start gap-2 text-sm text-text-secondary">
                      <span className="text-safe mt-0.5 shrink-0">✓</span>
                      {f}
                    </li>
                  ))}
                </ul>
                <button
                  onClick={() => { setShowApiForm(true); setApiForm((f) => ({ ...f, tier: t.tier })); }}
                  className={`w-full py-2 text-sm font-bold transition-colors ${
                    t.highlight
                      ? "bg-fraud text-white hover:bg-fraud/90"
                      : "border border-border text-text-secondary hover:text-white hover:border-white"
                  }`}
                >
                  {t.tier === "enterprise" ? "Contact Us" : "Get API Key"}
                </button>
              </div>
            ))}
          </div>

          <div className="bg-elevated border border-border p-5 mb-8">
            <p className="text-text-muted text-xs uppercase tracking-wider font-semibold mb-3">Quick Start</p>
            <pre className="text-sm text-text-secondary overflow-x-auto"><code>{`curl -X GET \\
  "${BASE || "https://api.fraudsense.zm"}/api/v1/community/lookup/+260971234567" \\
  -H "X-API-Key: fs_your_api_key_here"

# Response
{
  "phone_number": "+260971234567",
  "report_count": 3,
  "verified_count": 2,
  "confidence_score": 0.84,
  "risk_level": "high",
  "categories": ["mobile_money_fraud", "impersonation"],
  "reports": [...]
}`}</code></pre>
          </div>

          {showApiForm && !apiKeyResult && (
            <div className="bg-elevated border border-border p-6 max-w-lg">
              <p className="font-display text-lg text-white mb-4">Get your API Key</p>
              <form onSubmit={handleCreateKey} className="space-y-3">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Company / App Name *</label>
                  <input
                    required
                    value={apiForm.name}
                    onChange={(e) => setApiForm({ ...apiForm, name: e.target.value })}
                    placeholder="e.g. MoMo Shield, KwachaSafe"
                    className="w-full bg-surface border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Work Email *</label>
                  <input
                    required
                    type="email"
                    value={apiForm.email}
                    onChange={(e) => setApiForm({ ...apiForm, email: e.target.value })}
                    placeholder="you@company.com"
                    className="w-full bg-surface border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Plan</label>
                  <select
                    value={apiForm.tier}
                    onChange={(e) => setApiForm({ ...apiForm, tier: e.target.value })}
                    className="w-full bg-surface border border-border px-3 py-2.5 text-white text-sm outline-none focus:border-fraud transition-colors"
                  >
                    {TIERS.filter((t) => t.tier !== "enterprise").map((t) => (
                      <option key={t.tier} value={t.tier}>{t.name} — {t.limit}</option>
                    ))}
                  </select>
                </div>
                <div className="flex gap-3 pt-2">
                  <button
                    type="submit"
                    disabled={creatingKey}
                    className="px-5 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 disabled:opacity-50 transition-colors"
                  >
                    {creatingKey ? "Creating..." : "Generate Key"}
                  </button>
                  <button type="button" onClick={() => setShowApiForm(false)} className="px-5 py-2.5 border border-border text-text-secondary text-sm hover:text-white transition-colors">
                    Cancel
                  </button>
                </div>
              </form>
            </div>
          )}

          {apiKeyResult && (
            <div className="bg-elevated border border-safe/30 p-6 max-w-lg">
              <div className="flex items-center gap-2 mb-4">
                <CheckCircle size={18} className="text-safe" />
                <p className="text-safe font-semibold">API key created</p>
              </div>
              <p className="text-text-secondary text-sm mb-3">Copy your key now — it won't be shown again.</p>
              <div className="flex items-center gap-2 bg-surface border border-border px-3 py-2.5 mb-4">
                <code className="flex-1 text-xs font-mono text-white break-all">{apiKeyResult.raw_key}</code>
                <button onClick={() => copyKey(apiKeyResult.raw_key)} className="shrink-0 text-text-muted hover:text-white">
                  {keyCopied ? <Check size={14} className="text-safe" /> : <Copy size={14} />}
                </button>
              </div>
              <p className="text-text-muted text-xs">
                Plan: <span className="text-white capitalize">{apiKeyResult.tier}</span> &nbsp;·&nbsp;
                Daily limit: <span className="text-white">{apiKeyResult.daily_limit.toLocaleString()} lookups</span>
              </p>
            </div>
          )}
        </div>
      </section>

      {/* ── Footer ──────────────────────────────────────────────── */}
      <footer className="border-t border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-8">
          <div className="flex items-start justify-between mb-6">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <div className="w-7 h-7 bg-fraud flex items-center justify-center">
                  <Shield size={13} className="text-white" />
                </div>
                <span className="font-display text-white text-lg">FRAUD<span className="text-fraud">SENSE</span></span>
              </div>
              <p className="text-text-muted text-xs max-w-xs leading-relaxed">
                AI-powered fraud intelligence built for African financial markets. Zambia-based. Regionally focused.
              </p>
            </div>
            <div className="flex gap-10 text-xs">
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Platform</p>
                <div className="space-y-1.5">
                  <a href="#platform" className="block text-text-secondary hover:text-white transition-colors">Detection Engine</a>
                  <a href="#lookup" className="block text-text-secondary hover:text-white transition-colors">Community DB</a>
                  <a href="#api" className="block text-text-secondary hover:text-white transition-colors">Business API</a>
                </div>
              </div>
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Company</p>
                <div className="space-y-1.5">
                  <button onClick={() => navigate("/login")} className="block text-text-secondary hover:text-white transition-colors">Sign In</button>
                  <a href="#submit" className="block text-text-secondary hover:text-white transition-colors">Report a Scam</a>
                </div>
              </div>
            </div>
          </div>
          <div className="flex items-center justify-between pt-5 border-t border-border">
            <p className="text-text-muted text-xs">
              © {new Date().getFullYear()} FraudSense Technologies · Zambia
            </p>
            <div className="flex items-center gap-2 text-text-muted text-xs">
              <AlertTriangle size={11} />
              <span>Community reports are user-submitted. Verify before acting on any information.</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
