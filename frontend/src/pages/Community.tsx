import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle, Search, Upload, Code,
} from "lucide-react";
import axios from "axios";
import { useAuth } from "../context/AuthContext";

const BASE = import.meta.env.VITE_API_URL || "";
const api = axios.create({ baseURL: `${BASE}/api/v1` });

interface Stats {
  total_reports: number;
  verified_reports: number;
  pending_reports: number;
  unique_numbers_reported: number;
}

const tools = [
  {
    icon: <Search size={22} className="text-fraud" />,
    title: "Check a Number",
    description: "Search our verified database of scam phone numbers reported across Zambia. Free, no account required.",
    link: "/community/lookup",
    cta: "Lookup a Number \u2192",
  },
  {
    icon: <Upload size={22} className="text-fraud" />,
    title: "Report a Scam",
    description: "Help protect others by submitting scam phone numbers. All reports are reviewed before publication.",
    link: "/community/report",
    cta: "Submit a Report \u2192",
  },
  {
    icon: <Code size={22} className="text-fraud" />,
    title: "API Access",
    description: "Integrate real-time fraud intelligence into your platform. From free tier to enterprise.",
    link: "/community/api",
    cta: "View Plans \u2192",
  },
];

export function Community() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    api.get("/community/stats").then((r) => setStats(r.data)).catch(() => {});
  }, []);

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
            <a href="/community/lookup" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Lookup</a>
            <a href="/community/report" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Report</a>
            <a href="/community/api" className="text-sm text-text-secondary hover:text-text-primary transition-colors">API</a>
            {user ? (
              <button
                onClick={() => navigate("/")}
                className="px-4 py-2 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
              >
                Go to Platform \u2192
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
                  Request Access
                </button>
              </div>
            )}
          </nav>
        </div>
      </header>

      <section className="bg-surface min-h-[calc(100vh-64px)] flex items-center">
        <div className="max-w-6xl mx-auto px-6 py-16 w-full">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-4">
            Fraud Intelligence Platform
          </p>
          <h1 className="font-display text-5xl text-text-primary mb-5 leading-tight max-w-3xl">
            Protecting African Finance<br />from Fraud - in Real Time
          </h1>
          <p className="text-text-secondary text-lg mb-10 max-w-2xl leading-relaxed">
            FraudSense gives banks, fintechs, and mobile money operators real-time fraud detection,
            sub-second ML scoring, and a community intelligence database - built for African financial markets.
          </p>
          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => navigate("/login")}
              className="px-6 py-3 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
            >
              Request a Demo
            </button>
            <a
              href="/community/lookup"
              className="px-6 py-3 text-text-secondary text-sm font-medium hover:text-text-primary transition-colors"
            >
              Try Free Lookup
            </a>
          </div>
        </div>
      </section>

      {stats && (
        <div className="bg-elevated border-t border-border">
          <div className="max-w-6xl mx-auto px-6 py-12 flex flex-wrap gap-10">
            <div>
              <p className="font-display text-2xl text-text-primary">{stats.total_reports.toLocaleString()}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Community Submissions</p>
            </div>
            <div>
              <p className="font-display text-2xl text-safe">{stats.verified_reports.toLocaleString()}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Verified Reports</p>
            </div>
            <div>
              <p className="font-display text-2xl text-text-primary">{stats.unique_numbers_reported?.toLocaleString() ?? "-"}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Unique Numbers Flagged</p>
            </div>
            <div>
              <p className="font-display text-2xl text-text-primary">{stats.pending_reports.toLocaleString()}</p>
              <p className="text-text-muted text-xs uppercase tracking-wider mt-0.5">Pending Review</p>
            </div>
          </div>
        </div>
      )}

      <section className="border-t border-border">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">Community Tools</p>
          <h2 className="font-display text-3xl text-text-primary mb-10">
            Everything you need to fight fraud together
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {tools.map((tool) => (
              <a
                key={tool.title}
                href={tool.link}
                className="block bg-surface p-8 border border-border hover:border-fraud/50 transition-colors"
              >
                <div className="mb-5">{tool.icon}</div>
                <h3 className="font-display text-xl text-text-primary mb-3">{tool.title}</h3>
                <p className="text-text-secondary text-sm leading-relaxed mb-6">{tool.description}</p>
                <span className="text-fraud text-sm font-bold">{tool.cta}</span>
              </a>
            ))}
          </div>
        </div>
      </section>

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
