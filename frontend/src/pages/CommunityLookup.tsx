import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Search, AlertTriangle, CheckCircle,
  ChevronDown, ChevronUp, ExternalLink,
} from "lucide-react";
import axios from "axios";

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

const CATEGORIES = [
  { value: "mobile_money_fraud", label: "Mobile Money Fraud" },
  { value: "impersonation", label: "Impersonation" },
  { value: "phishing", label: "Phishing" },
  { value: "investment_scam", label: "Investment Scam" },
  { value: "loan_fraud", label: "Loan Fraud" },
  { value: "other", label: "Other" },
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

export function CommunityLookup() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [query, setQuery] = useState(searchParams.get("number") || "");
  const [result, setResult] = useState<LookupResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedReport, setExpandedReport] = useState<string | null>(null);

  useEffect(() => {
    const number = searchParams.get("number");
    if (number) {
      setLoading(true);
      api.get(`/community/lookup/${encodeURIComponent(number)}`)
        .then((r) => setResult(r.data))
        .catch(() => setError("Lookup failed. Please try again."))
        .finally(() => setLoading(false));
    }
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

  return (
    <div className="min-h-screen bg-black text-text-primary font-sans">
      <header className="bg-surface sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="font-display text-text-primary text-xl tracking-wide">
              FRAUDSENSE<span className="text-fraud"> ZM</span>
            </span>
          </div>
          <nav className="hidden md:flex items-center gap-6">
            <a href="/community/lookup" className="text-sm text-fraud font-medium transition-colors">Lookup</a>
            <a href="/community/report" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Report</a>
            <a href="/community/api" className="text-sm text-text-secondary hover:text-text-primary transition-colors">API</a>
            <button
              onClick={() => navigate("/login")}
              className="px-4 py-2 text-text-secondary text-sm font-medium hover:text-text-primary transition-colors"
            >
              Sign In
            </button>
            <button
              onClick={() => navigate("/login")}
              className="px-4 py-2 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
            >
              Request Access
            </button>
          </nav>
        </div>
      </header>

      <section className="border-t border-border">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">Free Community Tool</p>
          <h2 className="font-display text-3xl text-text-primary mb-3 leading-tight">
            Check Any Zambia Phone Number for Fraud
          </h2>
          <p className="text-text-secondary text-base mb-8 max-w-xl">
            Search our verified database of scam numbers reported across Zambia and the region.
            Free - no account required.
          </p>

          <form onSubmit={handleLookup} className="flex gap-3 max-w-xl">
            <div className="flex-1 flex items-center bg-elevated border border-border focus-within:border-fraud transition-colors">
              <Search size={16} className="text-text-muted ml-4 shrink-0" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="+260 97X XXX XXX"
                className="flex-1 bg-transparent px-3 py-3 text-text-primary placeholder-text-muted outline-none text-sm"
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

      {result && (
        <section className="max-w-6xl mx-auto px-6 py-8">
          <div className="bg-surface p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <p className="text-text-muted text-xs uppercase tracking-wider mb-1">Results for</p>
                <p className="font-display text-2xl text-text-primary">{result.phone_number}</p>
              </div>
              <RiskBadge level={result.risk_level} />
            </div>

            <div className="grid grid-cols-4 gap-4 mb-5 py-4">
              <div>
                <p className="font-display text-xl text-text-primary">{result.report_count}</p>
                <p className="text-text-muted text-xs mt-0.5">Reports</p>
              </div>
              <div>
                <p className="font-display text-xl text-safe">{result.verified_count}</p>
                <p className="text-text-muted text-xs mt-0.5">Verified</p>
              </div>
              <div>
                <p className="font-display text-xl text-text-primary">{(result.confidence_score * 100).toFixed(0)}%</p>
                <p className="text-text-muted text-xs mt-0.5">Confidence</p>
              </div>
              <div>
                <p className="font-display text-xl text-text-primary">{result.categories.length}</p>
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
                  <div key={report.id} className="bg-elevated p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <CategoryLabel cat={report.category} />
                          {report.status === "verified" && (
                            <span className="text-[11px] font-bold text-safe uppercase tracking-wider">Verified</span>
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
                            className="text-xs text-text-muted hover:text-text-primary mt-1 flex items-center gap-1"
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
                          Upvotes: {report.upvotes}
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <button
              onClick={() => navigate(`/community/report?phone=${encodeURIComponent(result.phone_number)}`)}
              className="mt-4 text-sm text-fraud hover:text-fraud/80 font-medium"
            >
              + Add a report for this number
            </button>
          </div>
        </section>
      )}

      <footer className="border-t border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-12">
          <div className="flex items-start justify-between mb-6">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="font-display text-text-primary text-lg">FRAUDSENSE<span className="text-fraud"> ZM</span></span>
              </div>
              <p className="text-text-muted text-xs max-w-xs leading-relaxed">
                AI-powered fraud intelligence built for African financial markets. Zambia-based. Regionally focused.
              </p>
            </div>
            <div className="flex gap-10 text-xs">
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Tools</p>
                <div className="space-y-1.5">
                  <a href="/community/lookup" className="block text-text-secondary hover:text-text-primary transition-colors">Number Lookup</a>
                  <a href="/community/report" className="block text-text-secondary hover:text-text-primary transition-colors">Report a Scam</a>
                  <a href="/community/api" className="block text-text-secondary hover:text-text-primary transition-colors">API Access</a>
                  <a href="/extension.zip" className="block text-text-secondary hover:text-text-primary transition-colors">Browser Extension</a>
                </div>
              </div>
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Company</p>
                <div className="space-y-1.5">
                  <button onClick={() => navigate("/login")} className="block text-text-secondary hover:text-text-primary transition-colors">Sign In</button>
                  <a href="/community" className="block text-text-secondary hover:text-text-primary transition-colors">Community Hub</a>
                </div>
              </div>
            </div>
          </div>
          <div className="flex items-center justify-between pt-5">
            <p className="text-text-muted text-xs">
              (c) {new Date().getFullYear()} FraudSense ZM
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
