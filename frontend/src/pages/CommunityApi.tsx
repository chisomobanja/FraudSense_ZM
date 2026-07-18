import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle, CheckCircle, Copy, Check,
} from "lucide-react";
import axios from "axios";

const BASE = import.meta.env.VITE_API_URL || "";
const api = axios.create({ baseURL: `${BASE}/api/v1` });

const TIERS = [
  {
    name: "Free",
    price: "K 0",
    limit: "100 lookups/day",
    features: ["REST API access", "JSON response", "Community reports", "Basic risk score"],
    highlight: false,
    tier: "free",
  },
  {
    name: "Starter",
    price: "K 199",
    limit: "10,000 lookups/day",
    features: ["Everything in Free", "Fraud scoring API", "Confidence scoring", "Category breakdown", "Email support"],
    highlight: false,
    tier: "starter",
  },
  {
    name: "Business",
    price: "K 990",
    limit: "100,000 lookups/day",
    features: ["Everything in Starter", "Bulk CSV lookup", "Webhook alerts", "Case management", "Priority support", "SLA guarantee"],
    highlight: true,
    tier: "business",
  },
  {
    name: "Enterprise",
    price: "Custom",
    limit: "Unlimited",
    features: ["Everything in Business", "Whitelabel option", "Custom integrations", "On-premise deployment", "Dedicated account manager"],
    highlight: false,
    tier: "enterprise",
  },
];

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
              FRAUDSENSE<span className="text-fraud"> ZM</span>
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
              Request Access
            </button>
          </nav>
        </div>
      </header>

      <section className="bg-surface border-t border-border">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-3">For Businesses</p>
          <h2 className="font-display text-3xl text-text-primary mb-3">Integrate fraud intelligence via API</h2>
          <p className="text-text-secondary text-base mb-12 max-w-2xl">
            Add real-time fraud number lookup to your mobile money app, lending platform, or KYC flow
            with a single API call.
          </p>

          <div className="grid grid-cols-4 gap-8 mb-12">
            {TIERS.map((t) => (
              <div
                key={t.name}
                className={`p-0 ${t.highlight ? "ring-1 ring-fraud rounded-md p-6" : ""}`}
              >
                {t.highlight && (
                  <p className="text-fraud text-[10px] font-bold uppercase tracking-widest mb-2">Most Popular</p>
                )}
                <p className="font-display text-xl text-text-primary mb-1">{t.name}</p>
                <p className="font-display text-2xl text-text-primary mb-1">{t.price}</p>
                <p className="text-text-muted text-xs mb-0.5">/month</p>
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
                      : "text-text-secondary hover:text-text-primary"
                  }`}
                >
                  {t.tier === "enterprise" ? "Contact Us" : "Get API Key"}
                </button>
              </div>
            ))}
          </div>

          <div className="bg-elevated p-5 mb-8">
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
            <div className="bg-elevated p-6 max-w-lg">
              <p className="font-display text-lg text-text-primary mb-4">Get your API Key</p>
              <form onSubmit={handleCreateKey} className="space-y-3">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Company / App Name *</label>
                  <input
                    required
                    value={apiForm.name}
                    onChange={(e) => setApiForm({ ...apiForm, name: e.target.value })}
                    placeholder="e.g. MoMo Shield, KwachaSafe"
                    className="w-full bg-surface border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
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
                    className="w-full bg-surface border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Plan</label>
                  <select
                    value={apiForm.tier}
                    onChange={(e) => setApiForm({ ...apiForm, tier: e.target.value })}
                    className="w-full bg-surface border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  >
                    {TIERS.filter((t) => t.tier !== "enterprise").map((t) => (
                      <option key={t.tier} value={t.tier}>{t.name} - {t.limit}</option>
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
              <p className="text-text-secondary text-sm mb-3">Copy your key now - it will not be shown again.</p>
              <div className="flex items-center gap-2 bg-surface px-3 py-2.5 mb-4">
                <code className="flex-1 text-xs font-mono text-text-primary break-all">{apiKeyResult.raw_key}</code>
                <button onClick={() => copyKey(apiKeyResult.raw_key)} className="shrink-0 text-text-muted hover:text-text-primary">
                  {keyCopied ? <Check size={14} className="text-safe" /> : <Copy size={14} />}
                </button>
              </div>
              <p className="text-text-muted text-xs">
                Plan: <span className="text-text-primary capitalize">{apiKeyResult.tier}</span> | Daily limit:{" "}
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
