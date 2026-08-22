import { useEffect, useState, useCallback, useRef } from "react";
import {
  LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";
import { AlertTriangle, ArrowLeftRight, Bell, FolderOpen, TrendingUp, Activity, Search } from "lucide-react";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { dashboardApi, communityApi } from "../services/api";
import { wsService } from "../services/websocket";
import { DashboardOverview, FraudTrendPoint, LiveTransaction, RiskLevel } from "../types";
import { formatDistanceToNow } from "date-fns";

const CUSTOM_TOOLTIP_STYLE = {
  contentStyle: { background: "#161616", border: "1px solid #222", borderRadius: 0 },
  labelStyle: { color: "#888", fontSize: 11 },
  itemStyle: { color: "#1A1A1A", fontSize: 12 },
};

const PHONE_REGEX = /^\+260\d{9,10}$/;
const RATE_LIMIT_MAX = 5;
const RATE_LIMIT_WINDOW_MS = 60000;

interface LookupResult {
  phone_number: string;
  report_count: number;
  verified_count: number;
  confidence_score: number;
  risk_level: "clean" | "low" | "medium" | "high";
  categories: string[];
}

interface RecentTransaction {
  id: string;
  amount: number;
  currency: string;
  sender: string;
  risk_level: "clean" | "low" | "medium" | "high" | "critical";
  fraud_score: number;
  provider: string;
  created_at: string;
}

function isDashboardOverview(value: unknown): value is DashboardOverview {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Record<string, unknown>;
  return [
    "total_transactions",
    "transactions_24h",
    "fraud_detected_24h",
    "fraud_rate_24h",
    "open_alerts",
    "open_cases",
    "volume_24h_zmw",
    "avg_fraud_score_24h",
  ].every((key) => typeof candidate[key] === "number");
}

function isFraudTrendPoint(value: unknown): value is FraudTrendPoint {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.date === "string" &&
    typeof candidate.total === "number" &&
    typeof candidate.fraud_count === "number" &&
    typeof candidate.avg_score === "number" &&
    typeof candidate.fraud_rate === "number"
  );
}

export function Dashboard() {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [trend, setTrend] = useState<FraudTrendPoint[]>([]);
  const [riskDist, setRiskDist] = useState<{ name: string; value: number }[]>([]);
  const [merchants, setMerchants] = useState<{ category: string; avg_fraud_score: number; transaction_count: number }[]>([]);
  const [recentActivity, setRecentActivity] = useState<RecentTransaction[]>([]);
  const [liveLog, setLiveLog] = useState<LiveTransaction["data"][]>([]);
  const [loading, setLoading] = useState(true);
  const [lookupQuery, setLookupQuery] = useState("");
  const [lookupResult, setLookupResult] = useState<LookupResult | null>(null);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState("");
  const [error, setError] = useState("");
  const lookupAttemptsRef = useRef(0);
  const lookupWindowRef = useRef(0);

  const fetchAll = useCallback(async () => {
    try {
      const [overviewRes, trendRes, distRes, merchantRes, activityRes] = await Promise.all([
        dashboardApi.overview(),
        dashboardApi.fraudTrend(14),
        dashboardApi.riskDistribution(),
        dashboardApi.topMerchants(),
        dashboardApi.recentActivity(10),
      ]);
      if (!overviewRes?.data || !trendRes?.data) {
        throw new Error("Invalid API response structure");
      }
      if (!isDashboardOverview(overviewRes.data)) {
        throw new Error("Invalid dashboard overview payload");
      }
      const validatedOverview = overviewRes.data;
      const validatedTrend = Array.isArray(trendRes.data) && trendRes.data.every(isFraudTrendPoint)
        ? trendRes.data
        : [];
      setOverview(validatedOverview);
      setTrend(validatedTrend);
      const dist = distRes.data.distribution as Record<string, number>;
      setRiskDist(Object.entries(dist).map(([name, value]) => ({ name, value })));
      setMerchants(merchantRes.data);
      setRecentActivity(activityRes.data);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unknown error";
      setError("Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
    wsService.connect();
    const unsub = wsService.subscribe((msg) => {
      const event = msg as LiveTransaction;
      if (event.event === "transaction_scored") {
        setLiveLog((prev) => [event.data, ...prev].slice(0, 20));
        if (event.data.risk_level === "high" || event.data.risk_level === "critical") {
          fetchAll();
        }
      }
    });
    const interval = setInterval(fetchAll, 30000);
    return () => {
      unsub();
      clearInterval(interval);
    };
  }, [fetchAll]);

  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = lookupQuery.trim();
    if (!trimmed) return;

    if (!PHONE_REGEX.test(trimmed)) {
      setLookupError("Phone number lookup failed. Verify the format (+260XXXXXXXXX) and try again.");
      return;
    }

    if (lookupAttemptsRef.current >= RATE_LIMIT_MAX && Date.now() - lookupWindowRef.current < RATE_LIMIT_WINDOW_MS) {
      setLookupError("Rate limit exceeded. Try again in a moment.");
      return;
    }

    lookupAttemptsRef.current += 1;
    if (lookupWindowRef.current === 0) {
      lookupWindowRef.current = Date.now();
    }

    setLookupLoading(true);
    setLookupError("");
    setLookupResult(null);
    try {
      const r = await communityApi.lookup(trimmed);
      setLookupResult(r.data);
    } catch {
      setLookupError("Phone number lookup failed. Verify the format (+260XXXXXXXXX) and try again.");
    } finally {
      setLookupLoading(false);
    }
  };

  if (loading) return <PageLoader />;

  const kpis = [
    { label: "Transactions — Last 24h", value: (overview?.transactions_24h ?? 0).toLocaleString(), sub: `${(overview?.total_transactions ?? 0).toLocaleString()} total`, icon: ArrowLeftRight, accent: "#1565C0" },
    { label: "Fraud Detected — 24h", value: overview?.fraud_detected_24h ?? 0, sub: `${overview?.fraud_rate_24h ?? 0}%`, icon: AlertTriangle, accent: "#E8192C" },
    { label: "Open Alerts — Pending", value: overview?.open_alerts ?? 0, sub: "pending", icon: Bell, accent: "#FFB300" },
    { label: "Active Cases — Investigating", value: overview?.open_cases ?? 0, sub: "investigating", icon: FolderOpen, accent: "#00CC6A" },
  ];

  return (
    <div className="fade-in">
      <Header
        title="Dashboard"
        subtitle="Real-time fraud intelligence—up to the second"
      />

      {/* Free Lookup */}
      <section className="pb-8 mb-8 border-b border-border">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-8 h-8 flex items-center justify-center bg-fraud/10">
            <Search size={18} className="text-fraud" />
          </div>
          <div>
            <h2 className="font-display text-lg text-text-primary">Free Community Lookup</h2>
            <p className="text-text-secondary text-sm mt-0.5">Check any Zambia phone number against our fraud database</p>
          </div>
        </div>
        <form onSubmit={handleLookup} className="flex gap-3 max-w-2xl">
          <div className="flex-1 flex items-center border border-border focus-within:border-fraud transition-colors">
            <Search size={16} className="text-text-muted ml-4 shrink-0" />
            <input
              value={lookupQuery}
              onChange={(e) => setLookupQuery(e.target.value)}
              placeholder="+260 97X XXX XXX"
              className="flex-1 bg-transparent px-3 py-3 text-text-primary placeholder-text-muted outline-none text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={lookupLoading}
            className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-fraud/90 transition-colors disabled:opacity-50"
          >
            {lookupLoading ? "Searching..." : "Lookup"}
          </button>
        </form>
        {lookupError && <p className="text-fraud text-sm mt-3">{lookupError}</p>}
        {lookupResult && (
          <div className="mt-4 border border-border px-5 py-4">
            <div className="flex items-start justify-between mb-4">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">Results for</p>
                <p className="font-display text-xl text-text-primary">{lookupResult.phone_number}</p>
              </div>
              {lookupResult.risk_level !== "clean" && (
                <span className={`risk-${lookupResult.risk_level} text-xs font-display font-semibold tracking-wider`}>
                  {lookupResult.risk_level.toUpperCase()}
                </span>
              )}
            </div>
            <div className="grid grid-cols-4 gap-4 mb-4">
              <div>
                <p className="font-display text-lg text-text-primary">{lookupResult.report_count}</p>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Reports</p>
              </div>
              <div>
                <p className="font-display text-lg text-safe">{lookupResult.verified_count}</p>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Verified</p>
              </div>
              <div>
                <p className="font-display text-lg text-text-primary">{(lookupResult.confidence_score * 100).toFixed(0)}%</p>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Confidence</p>
              </div>
              <div>
                <p className="font-display text-lg text-text-primary">{lookupResult.categories.length}</p>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Categories</p>
              </div>
            </div>
            {lookupResult.categories.length > 0 && (
              <div className="flex flex-wrap gap-2 mb-3">
                {lookupResult.categories.map((c) => (
                  <span key={c} className="inline-block px-2 py-0.5 text-[11px] font-medium border border-border text-text-secondary">
                    {c.replace(/_/g, " ")}
                  </span>
                ))}
              </div>
            )}
            {lookupResult.report_count === 0 && (
              <div className="flex items-center gap-2 py-2 text-safe">
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>
                <p className="text-sm">No reports found. This number appears clean.</p>
              </div>
            )}
          </div>
        )}
      </section>

      {/* KPI Strip */}
      <div className="pb-8 mb-8 border-b border-border">
        <div className="flex flex-col xl:flex-row">
          {kpis.map((k) => (
            <div key={k.label} className="flex items-center gap-4 px-5 py-4 border-b xl:border-b-0 xl:border-r xl:last:border-r-0 border-border hover:bg-[#F9FAFB] transition-colors">
              <div
                className="w-9 h-9 flex items-center justify-center shrink-0"
                style={{ backgroundColor: `${k.accent}18` }}
              >
                <k.icon size={16} style={{ color: k.accent }} />
              </div>
              <div className="min-w-0">
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted truncate">{k.label}</p>
                <div className="flex items-baseline gap-2">
                  <span className="font-display text-2xl text-text-primary" style={{ color: k.accent }}>{k.value}</span>
                  <span className="text-[10px] font-bold uppercase tracking-widest text-text-muted">{k.sub}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Fraud Trend + Risk Distribution */}
      <div className="pb-8 mb-8 border-b border-border">
        <div className="grid grid-cols-1 xl:grid-cols-3">
          <div className="px-5 py-4 xl:col-span-2 border-b xl:border-b-0 xl:border-r border-border">
            <div className="flex items-center justify-between mb-4">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Fraud Rate - 14 Days</p>
                <p className="font-display text-2xl text-text-primary mt-1">
                  {trend[trend.length - 1]?.fraud_rate?.toFixed(1) ?? "0"}%
                </p>
              </div>
              <TrendingUp size={18} className="text-text-muted" />
            </div>
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={trend} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                <defs>
                  <linearGradient id="fraudGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#E8192C" stopOpacity={0.15} />
                    <stop offset="95%" stopColor="#E8192C" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="2 4" stroke="#1C1C1C" />
                <XAxis dataKey="date" tick={{ fill: "#555", fontSize: 10 }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fill: "#555", fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => `${v}%`} />
                <Tooltip {...CUSTOM_TOOLTIP_STYLE} formatter={(v: number) => [`${v}%`, "Fraud Rate"]} />
                <Area type="monotone" dataKey="fraud_rate" stroke="#E8192C" strokeWidth={2} fill="url(#fraudGrad)" dot={false} />
                <Line type="monotone" dataKey="avg_score" stroke="#1565C0" strokeWidth={1.5} dot={false} strokeDasharray="4 2" />
              </AreaChart>
            </ResponsiveContainer>
            <div className="flex gap-4 mt-2">
              <div className="flex items-center gap-2 text-xs text-text-muted">
                <span className="w-4 h-0.5 bg-fraud inline-block" /> Fraud Rate
              </div>
              <div className="flex items-center gap-2 text-xs text-text-muted">
                <span className="w-4 h-0.5 bg-info inline-block border-dashed" /> Avg Score
              </div>
            </div>
          </div>

          <div className="px-5 py-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">Risk Distribution</p>
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={riskDist} layout="vertical" margin={{ left: 0, right: 20 }}>
                <XAxis type="number" tick={{ fill: "#555", fontSize: 10 }} tickLine={false} axisLine={false} />
                <YAxis type="category" dataKey="name" tick={{ fill: "#888", fontSize: 11 }} tickLine={false} axisLine={false} width={60} />
                <Tooltip {...CUSTOM_TOOLTIP_STYLE} />
                <Bar dataKey="value" radius={0} fill="#E8192C"
                  label={{ position: "right", fill: "#888", fontSize: 10 }}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Merchant Risk + Recent Transactions */}
      <div className="pb-8 mb-8 border-b border-border">
        <div className="grid grid-cols-1 xl:grid-cols-3">
          <div className="px-5 py-4 border-b xl:border-b-0 xl:border-r border-border">
            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">Merchant Risk</p>
            <div className="space-y-4">
              {merchants.slice(0, 6).map((m) => (
                <div key={m.category}>
                  <div className="flex justify-between mb-1">
                    <span className="text-xs text-text-secondary font-medium truncate pr-2">{m.category.replace(/_/g, " ")}</span>
                    <span className="text-xs font-display text-text-muted shrink-0">
                      {Math.round(m.avg_fraud_score * 100)}%
                    </span>
                  </div>
                  <div className="h-1 bg-[#E5E7EB]">
                    <div
                      className="h-full"
                      style={{
                        width: `${Math.round(m.avg_fraud_score * 100)}%`,
                        backgroundColor: m.avg_fraud_score > 0.5 ? "#E8192C" : m.avg_fraud_score > 0.3 ? "#FFB300" : "#00CC6A",
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="px-5 py-4 xl:col-span-2">
            <div className="flex items-center justify-between mb-4">
              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Recent Transactions</p>
              <Activity size={14} className="text-text-muted" />
            </div>
            <div className="space-y-1">
              {recentActivity.map((t) => {
                return (
                  <div key={t.id} className="flex items-center justify-between py-2 hover:bg-[#F9FAFB] px-2 -mx-2 transition-colors">
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="text-text-muted text-[11px] w-12 shrink-0 font-medium">{t.provider?.toUpperCase()}</span>
                      <span className="font-display text-text-primary text-sm">{t.amount.toLocaleString()} <span className="text-text-muted text-xs">{t.currency}</span></span>
                      <span className="text-text-muted text-xs truncate">{t.sender}</span>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      {t.risk_level && (
                        <span className={`risk-${t.risk_level} text-[10px] font-display font-semibold tracking-wider`}>
                          {t.risk_level.toUpperCase()}
                        </span>
                      )}
                      <span className="text-text-muted text-[10px]">{formatDistanceToNow(new Date(t.created_at), { addSuffix: true })}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Live WS feed */}
      {liveLog.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Live Transaction Feed</p>
            <span className="w-2 h-2 rounded-full bg-safe pulse-dot" />
            <span className="text-safe text-[10px] font-bold uppercase tracking-wider">LIVE</span>
          </div>
          <div className="space-y-1 max-h-48 overflow-y-auto border border-border px-5 py-4">
            {liveLog.map((item, i) => (
              <div key={i} className="flex items-center justify-between py-1.5 text-xs fade-in">
                <span className="text-text-muted font-mono">{item.id?.slice(0, 8)}...</span>
                <span className="font-display text-text-primary">{item.amount} {item.currency}</span>
                <span className="text-text-muted">{item.sender_account}</span>
                <span className={`risk-${item.risk_level} text-[10px] font-display font-semibold tracking-wider`}>
                  {item.risk_level.toUpperCase()}
                </span>
                <span
                  className="font-display w-16 text-right"
                  style={{ color: item.fraud_score >= 0.75 ? "#E8192C" : item.fraud_score >= 0.45 ? "#FFB300" : "#00CC6A" }}
                >
                  {Math.round(item.fraud_score * 100)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
