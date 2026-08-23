import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle, Search, Upload, Code, ArrowRight, BarChart3, Download,
} from "lucide-react";
import axios from "axios";
import { useAuth } from "../context/AuthContext";

const api = axios.create({ baseURL: `${import.meta.env.VITE_API_URL || ""}/api/v1` });

interface Stats {
  total_reports: number;
  verified_reports: number;
  pending_reports: number;
  unique_numbers_reported: number;
}

export function Community() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    api.get("/community/stats").then((r) => setStats(r.data)).catch(() => {});
  }, []);

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    navigate(`/community/lookup?number=${encodeURIComponent(query.trim())}`);
  }

  return (
    <div className="min-h-screen bg-black text-text-primary font-sans">
      <header className="bg-surface sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="font-display text-text-primary text-xl tracking-wide">
              FRAUDSENSE<span className="text-fraud"> LABS</span>
            </span>
          </div>
          <nav className="hidden md:flex items-center gap-6">
            <a href="/research" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Research</a>
            <a href="https://blog.fraudsenselabs.com" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Blog</a>
            <a href="/community/lookup" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Lookup</a>
            <a href="/community/report" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Report</a>
            <a href="/community/api" className="text-sm text-text-secondary hover:text-text-primary transition-colors">API</a>
            {user ? (
              <button
                onClick={() => navigate("/app")}
                className="px-4 py-2 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
              >
                Go to Platform &rarr;
              </button>
            ) : (
              <div className="flex items-center gap-2">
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
                  Research Login
                </button>
              </div>
            )}
          </nav>
        </div>
      </header>

      <section className="bg-surface border-b border-border">
        <div className="max-w-6xl mx-auto px-6">
          <div className="py-20">
            <h1 className="font-display text-5xl text-text-primary mb-4 leading-tight max-w-3xl">
              Check any phone number. See if it's been reported.
            </h1>
            <p className="text-text-secondary text-lg mb-10 max-w-lg leading-relaxed">
              FraudSense Labs is an open fraud research project tracking scam numbers reported across Zambia and the region.
              Search the community dataset below with no account required.
            </p>

            <div className="flex flex-wrap gap-3 mb-8">
              <a
                href="/research"
                className="px-5 py-3 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
              >
                Open Research Matrix
              </a>
              <a
                href="https://blog.fraudsenselabs.com"
                className="px-5 py-3 border border-border text-text-primary text-sm font-bold hover:border-fraud/60 transition-colors"
              >
                Read the Blog
              </a>
            </div>

            <form onSubmit={handleSearch} className="flex gap-3 max-w-xl">
              <div className="flex-1 flex items-center bg-elevated border border-border focus-within:border-fraud transition-colors">
                <Search size={16} className="text-text-muted ml-4 shrink-0" />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="+260 97X XXX XXX"
                  className="flex-1 bg-transparent px-3 py-3.5 text-text-primary placeholder-text-muted outline-none text-sm"
                />
              </div>
              <button
                type="submit"
                className="px-7 py-3.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors flex items-center gap-2"
              >
                Check <ArrowRight size={14} />
              </button>
            </form>
            <p className="text-text-muted text-xs mt-4">
              Try it - type any Zambian phone number above
            </p>
          </div>
        </div>
      </section>

      {stats && (
        <div className="border-b border-border">
          <div className="max-w-6xl mx-auto px-6 py-12">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-8">
              <div>
                <p className="font-display text-2xl text-text-primary">{stats.total_reports.toLocaleString()}</p>
                <p className="text-text-muted text-xs uppercase tracking-wider mt-1">Community Submissions</p>
              </div>
              <div>
                <p className="font-display text-2xl text-safe">{stats.verified_reports.toLocaleString()}</p>
                <p className="text-text-muted text-xs uppercase tracking-wider mt-1">Verified Reports</p>
              </div>
              <div>
                <p className="font-display text-2xl text-text-primary">{stats.unique_numbers_reported?.toLocaleString() ?? "-"}</p>
                <p className="text-text-muted text-xs uppercase tracking-wider mt-1">Unique Numbers Flagged</p>
              </div>
              <div>
                <p className="font-display text-2xl text-text-primary">{stats.pending_reports.toLocaleString()}</p>
                <p className="text-text-muted text-xs uppercase tracking-wider mt-1">Pending Review</p>
              </div>
            </div>
          </div>
        </div>
      )}

      <section>
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-2">Tools</p>
          <h2 className="font-display text-3xl text-text-primary mb-12">
            More ways to fight fraud
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            <a
              href="/community/report"
              className="flex items-start gap-5 bg-surface p-8 border border-border hover:border-fraud/50 transition-colors"
            >
              <div className="shrink-0 mt-1">
                <Upload size={20} className="text-fraud" />
              </div>
              <div>
                <h3 className="font-display text-lg text-text-primary mb-2">Report a Scam Number</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-3">
                  Someone called or texted you with a scam? Submit the number so others can see it too.
                </p>
                <span className="text-fraud text-sm font-medium">Submit a report &rarr;</span>
              </div>
            </a>
            <a
              href="/community/api"
              className="flex items-start gap-5 bg-surface p-8 border border-border hover:border-fraud/50 transition-colors"
            >
              <div className="shrink-0 mt-1">
                <Code size={20} className="text-fraud" />
              </div>
              <div>
                <h3 className="font-display text-lg text-text-primary mb-2">API &amp; Integrations</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-3">
                  Use the community lookup API for research, prototypes, civic tooling, and defensive integrations.
                </p>
                <span className="text-fraud text-sm font-medium">View API docs &rarr;</span>
              </div>
            </a>
            <a
              href="/research"
              className="flex items-start gap-5 bg-surface p-8 border border-border hover:border-fraud/50 transition-colors"
            >
              <div className="shrink-0 mt-1">
                <BarChart3 size={20} className="text-fraud" />
              </div>
              <div>
                <h3 className="font-display text-lg text-text-primary mb-2">Fraud TTP Matrix</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-3">
                  Explore the fraud technique taxonomy modeled after MITRE ATT&CK — tactics, techniques, detection coverage, and indicators.
                </p>
                <span className="text-fraud text-sm font-medium">Open Matrix &rarr;</span>
              </div>
            </a>
            <a
              href="https://blog.fraudsenselabs.com"
              className="flex items-start gap-5 bg-surface p-8 border border-border hover:border-fraud/50 transition-colors"
            >
              <div className="shrink-0 mt-1">
                <BarChart3 size={20} className="text-fraud" />
              </div>
              <div>
                <h3 className="font-display text-lg text-text-primary mb-2">Threat Research Blog</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-3">
                  Publish advisories, scam breakdowns, fraud trend reports, and product updates at a dedicated public subdomain.
                </p>
                <span className="text-fraud text-sm font-medium">Visit Blog &rarr;</span>
              </div>
            </a>
            <a
              href="/extension.zip"
              className="flex items-start gap-5 bg-surface p-8 border border-border hover:border-fraud/50 transition-colors"
            >
              <div className="shrink-0 mt-1">
                <Download size={20} className="text-fraud" />
              </div>
              <div>
                <h3 className="font-display text-lg text-text-primary mb-2">Browser Extension</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-3">
                  Install the FraudSense Labs Chrome extension. Auto-detect scam numbers on any page, right-click lookup, and one-click reporting.
                </p>
                <span className="text-fraud text-sm font-medium">Download Extension &rarr;</span>
              </div>
            </a>
          </div>
        </div>
      </section>

      <footer className="border-t border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-12">
          <div className="flex items-start justify-between mb-6">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="font-display text-text-primary text-lg">FRAUDSENSE<span className="text-fraud"> LABS</span></span>
              </div>
              <p className="text-text-muted text-xs max-w-xs leading-relaxed">
                An open, community-driven fraud research lab building public-interest intelligence for Zambia and the region.
              </p>
            </div>
            <div className="flex gap-10 text-xs">
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Tools</p>
                <div className="space-y-1.5">
                  <a href="/community/lookup" className="block text-text-secondary hover:text-text-primary transition-colors">Number Lookup</a>
                  <a href="/community/report" className="block text-text-secondary hover:text-text-primary transition-colors">Report a Scam</a>
                  <a href="/community/api" className="block text-text-secondary hover:text-text-primary transition-colors">Open API</a>
                  <a href="/research" className="block text-text-secondary hover:text-text-primary transition-colors">Fraud TTP Matrix</a>
                  <a href="https://blog.fraudsenselabs.com" className="block text-text-secondary hover:text-text-primary transition-colors">Threat Research Blog</a>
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
              (c) {new Date().getFullYear()} FraudSense Labs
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
