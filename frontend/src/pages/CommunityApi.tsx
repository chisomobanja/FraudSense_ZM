import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle, CheckCircle, Copy, Check, Code2, Shield, Database, FlaskConical,
} from "lucide-react";
import axios from "axios";

const BASE = import.meta.env.VITE_API_URL || "";
const api = axios.create({ baseURL: `${BASE}/api/v1` });

export function CommunityApi() {
  const navigate = useNavigate();
  const [showApiForm, setShowApiForm] = useState(false);
  const [apiForm, setApiForm] = useState({ name: "", email: "", tier: "free" });
  const [apiKeyResult, setApiKeyResult] = useState<{ raw_key: string; tier: string; daily_limit: number } | null>(null);
  const [keyCopied, setKeyCopied] = useState(false);
  const [creatingKey, setCreatingKey] = useState(false);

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
      <header className="bg-surface sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="font-display text-text-primary text-xl tracking-wide">
              FRAUDSENSE<span className="text-fraud"> LABS</span>
            </span>
          </div>
          <nav className="hidden md:flex items-center gap-6">
            <a href="/community/lookup" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Lookup</a>
            <a href="/community/report" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Report</a>
            <a href="/community/api" className="text-sm text-fraud font-medium transition-colors">API</a>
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
          </nav>
        </div>
      </header>

      <section className="bg-surface border-t border-border">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">Open Developer Access</p>
          <h2 className="font-display text-3xl text-text-primary mb-3">Use the FraudSense Labs community lookup API</h2>
          <p className="text-text-secondary text-base mb-10 max-w-3xl">
            This API is part of an open fraud research project, not a direct-profit product. Use it for civic tools,
            fraud research, newsroom workflows, prototypes, and defensive integrations. If you need higher limits for
            legitimate research or public-interest deployments, request an expanded quota from the lab.
          </p>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
            <div className="bg-elevated p-6 border border-border">
              <Shield size={18} className="text-fraud mb-3" />
              <p className="font-display text-lg text-text-primary mb-2">Open by default</p>
              <p className="text-text-secondary text-sm leading-relaxed">
                Start with a free API key for the community lookup dataset. No paid plan is required for the public API flow.
              </p>
            </div>
            <div className="bg-elevated p-6 border border-border">
              <FlaskConical size={18} className="text-fraud mb-3" />
              <p className="font-display text-lg text-text-primary mb-2">Research-first</p>
              <p className="text-text-secondary text-sm leading-relaxed">
                Designed for experimentation, fraud trend monitoring, prototype integrations, and public-interest analysis.
              </p>
            </div>
            <div className="bg-elevated p-6 border border-border">
              <Database size={18} className="text-fraud mb-3" />
              <p className="font-display text-lg text-text-primary mb-2">Quota managed</p>
              <p className="text-text-secondary text-sm leading-relaxed">
                Daily limits protect the shared infrastructure. Higher limits can be granted for trusted research or institutional use.
              </p>
            </div>
          </div>

          <div className="bg-elevated p-5 mb-8">
            <p className="text-text-muted text-xs uppercase tracking-wider font-semibold mb-3">Quick Start</p>
            <pre className="text-sm text-text-secondary overflow-x-auto"><code>{`curl -X GET \\
  "${BASE || "https://api.fraudsenselabs.org"}/api/v1/community/lookup/+260971234567" \\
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

          <div className="flex flex-wrap items-center gap-4 mb-10">
            <button
              onClick={() => setShowApiForm(true)}
              className="px-5 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
            >
              Generate Free API Key
            </button>
            <a
              href="/research"
              className="px-5 py-2.5 border border-border text-text-secondary text-sm font-medium hover:text-text-primary transition-colors"
            >
              Explore Fraud Matrix
            </a>
          </div>

          {showApiForm && !apiKeyResult && (
            <div className="bg-elevated p-6 max-w-lg border border-border">
              <div className="flex items-center gap-2 mb-4">
                <Code2 size={16} className="text-fraud" />
                <p className="font-display text-lg text-text-primary">Generate a research API key</p>
              </div>
              <form onSubmit={handleCreateKey} className="space-y-3">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Project Name *</label>
                  <input
                    required
                    value={apiForm.name}
                    onChange={(e) => setApiForm({ ...apiForm, name: e.target.value })}
                    placeholder="e.g. Scam Watch Zambia, newsroom prototype, KYC pilot"
                    className="w-full bg-surface border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Email *</label>
                  <input
                    required
                    type="email"
                    value={apiForm.email}
                    onChange={(e) => setApiForm({ ...apiForm, email: e.target.value })}
                    placeholder="you@fraudsenselabs.org"
                    className="w-full bg-surface border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div className="rounded border border-border bg-surface px-3 py-3 text-xs text-text-secondary leading-relaxed">
                  Free keys are rate-limited to protect the shared dataset. If you need a higher quota for responsible
                  research or public-interest use, contact the lab after generating your initial key.
                </div>
                <div className="flex gap-3 pt-2">
                  <button
                    type="submit"
                    disabled={creatingKey}
                    className="px-5 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 disabled:opacity-50 transition-colors"
                  >
                    {creatingKey ? "Creating..." : "Generate Key"}
                  </button>
                  <button type="button" onClick={() => setShowApiForm(false)} className="px-5 py-2.5 text-text-secondary text-sm hover:text-text-primary transition-colors">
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
              <p className="text-text-secondary text-sm mb-3">Copy your key now. It will not be shown again.</p>
              <div className="flex items-center gap-2 bg-surface px-3 py-2.5 mb-4">
                <code className="flex-1 text-xs font-mono text-text-primary break-all">{apiKeyResult.raw_key}</code>
                <button onClick={() => copyKey(apiKeyResult.raw_key)} className="shrink-0 text-text-muted hover:text-text-primary">
                  {keyCopied ? <Check size={14} className="text-safe" /> : <Copy size={14} />}
                </button>
              </div>
              <p className="text-text-muted text-xs">
                Tier: <span className="text-text-primary capitalize">{apiKeyResult.tier}</span> | Daily limit:{" "}
                <span className="text-text-primary">{apiKeyResult.daily_limit.toLocaleString()} lookups</span>
              </p>
            </div>
          )}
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
                Open fraud research infrastructure for Zambia and the region.
              </p>
            </div>
            <div className="flex gap-10 text-xs">
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Tools</p>
                <div className="space-y-1.5">
                  <a href="/community/lookup" className="block text-text-secondary hover:text-text-primary transition-colors">Number Lookup</a>
                  <a href="/community/report" className="block text-text-secondary hover:text-text-primary transition-colors">Report a Scam</a>
                  <a href="/community/api" className="block text-text-secondary hover:text-text-primary transition-colors">Open API</a>
                  <a href="/extension.zip" className="block text-text-secondary hover:text-text-primary transition-colors">Browser Extension</a>
                </div>
              </div>
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Lab</p>
                <div className="space-y-1.5">
                  <button onClick={() => navigate("/login")} className="block text-text-secondary hover:text-text-primary transition-colors">Sign In</button>
                  <a href="/community" className="block text-text-secondary hover:text-text-primary transition-colors">Community Hub</a>
                  <a href="/research" className="block text-text-secondary hover:text-text-primary transition-colors">Research Matrix</a>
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
