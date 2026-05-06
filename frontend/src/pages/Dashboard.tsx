import { useEffect, useState, useCallback } from "react";
import {
  LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";
import { AlertTriangle, ArrowLeftRight, Bell, FolderOpen, TrendingUp, Activity } from "lucide-react";
import { Header } from "../components/Layout/Header";
import { RiskBadge } from "../components/Common/RiskBadge";
import { PageLoader } from "../components/Common/Spinner";
import { dashboardApi } from "../services/api";
import { wsService } from "../services/websocket";
import { DashboardOverview, FraudTrendPoint, LiveTransaction, RiskLevel } from "../types";
import { formatDistanceToNow } from "date-fns";

const CUSTOM_TOOLTIP_STYLE = {
  contentStyle: { background: "#161616", border: "1px solid #222", borderRadius: 0 },
  labelStyle: { color: "#888", fontSize: 11 },
  itemStyle: { color: "#F5F5F5", fontSize: 12 },
};

export function Dashboard() {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [trend, setTrend] = useState<FraudTrendPoint[]>([]);
  const [riskDist, setRiskDist] = useState<{ name: string; value: number }[]>([]);
  const [merchants, setMerchants] = useState<{ category: string; avg_fraud_score: number; transaction_count: number }[]>([]);
  const [recentActivity, setRecentActivity] = useState<Record<string, unknown>[]>([]);
  const [liveLog, setLiveLog] = useState<LiveTransaction["data"][]>([]);
  const [loading, setLoading] = useState(true);

  const fetchAll = useCallback(async () => {
    try {
      const [overviewRes, trendRes, distRes, merchantRes, activityRes] = await Promise.all([
        dashboardApi.overview(),
        dashboardApi.fraudTrend(14),
        dashboardApi.riskDistribution(),
        dashboardApi.topMerchants(),
        dashboardApi.recentActivity(10),
      ]);
      setOverview(overviewRes.data);
      setTrend(trendRes.data);
      const dist = distRes.data.distribution as Record<string, number>;
      setRiskDist(Object.entries(dist).map(([name, value]) => ({ name, value })));
      setMerchants(merchantRes.data);
      setRecentActivity(activityRes.data);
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

  if (loading) return <PageLoader />;

  const kpis = [
    { label: "Transactions (24h)", value: (overview?.transactions_24h ?? 0).toLocaleString(), sub: `${(overview?.total_transactions ?? 0).toLocaleString()} total`, icon: ArrowLeftRight, accent: "#1565C0" },
    { label: "Fraud Detected", value: overview?.fraud_detected_24h ?? 0, sub: `${overview?.fraud_rate_24h ?? 0}%`, icon: AlertTriangle, accent: "#E8192C" },
    { label: "Open Alerts", value: overview?.open_alerts ?? 0, sub: "pending", icon: Bell, accent: "#FFB300" },
    { label: "Active Cases", value: overview?.open_cases ?? 0, sub: "investigating", icon: FolderOpen, accent: "#00CC6A" },
  ];

  return (
    <div className="fade-in">
      <Header
        title="Dashboard"
        subtitle="Real-time fraud intelligence overview"
      />

      {/* Compact KPI Strip — single card with inline metrics */}
      <div className="bg-card mb-6">
        <div className="grid grid-cols-2 xl:grid-cols-4 divide-x divide-elevated">
          {kpis.map((k) => (
            <div key={k.label} className="px-5 py-4 flex items-center gap-4">
              <div
                className="w-9 h-9 flex items-center justify-center shrink-0"
                style={{ backgroundColor: `${k.accent}18` }}
              >
                <k.icon size={16} style={{ color: k.accent }} />
              </div>
              <div className="min-w-0">
                <p className="text-text-muted text-[10px] font-semibold uppercase tracking-widest truncate">{k.label}</p>
                <div className="flex items-baseline gap-2">
                  <span className="font-display text-2xl text-text-primary" style={{ color: k.accent }}>{k.value}</span>
                  <span className="text-text-muted text-[10px]">{k.sub}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Combined: Fraud Trend + Risk Distribution — single card, split layout */}
      <div className="bg-card p-5 mb-6">
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          {/* Fraud Trend (2/3 width) */}
          <div className="xl:col-span-2">
            <div className="flex items-center justify-between mb-4">
              <div>
                <p className="text-text-muted text-xs font-semibold uppercase tracking-widest">Fraud Rate — 14 Days</p>
                <p className="font-display text-text-primary text-2xl mt-1">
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

          {/* Risk Distribution (1/3 width) — inside the same card */}
          <div className="xl:border-l xl:border-elevated xl:pl-6">
            <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-4">Risk Distribution</p>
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

      {/* Combined: Merchant Risk + Recent Transactions — single card, split layout */}
      <div className="bg-card p-5 mb-4">
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          {/* Merchant risk (1/3) */}
          <div>
            <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-4">Merchant Risk</p>
            <div className="space-y-3">
              {merchants.slice(0, 6).map((m) => (
                <div key={m.category}>
                  <div className="flex justify-between mb-1">
                    <span className="text-xs text-text-secondary font-medium truncate pr-2">{m.category.replace(/_/g, " ")}</span>
                    <span className="text-xs font-display text-text-muted shrink-0">
                      {Math.round(m.avg_fraud_score * 100)}%
                    </span>
                  </div>
                  <div className="h-1 bg-elevated">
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

          {/* Recent activity (2/3) */}
          <div className="xl:col-span-2 xl:border-l xl:border-elevated xl:pl-6">
            <div className="flex items-center justify-between mb-4">
              <p className="text-text-muted text-xs font-semibold uppercase tracking-widest">Recent Transactions</p>
              <Activity size={14} className="text-text-muted" />
            </div>
            <div className="space-y-1">
              {recentActivity.map((tx) => {
                const t = tx as { id: string; amount: number; currency: string; sender: string; risk_level: string; fraud_score: number; provider: string; created_at: string };
                return (
                  <div key={t.id} className="flex items-center justify-between py-2 hover:bg-elevated px-2 -mx-2 transition-colors">
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="text-text-muted text-[11px] w-12 shrink-0 font-medium">{t.provider?.toUpperCase()}</span>
                      <span className="font-display text-text-primary text-sm">{t.amount.toLocaleString()} <span className="text-text-muted text-xs">{t.currency}</span></span>
                      <span className="text-text-muted text-xs truncate">{t.sender}</span>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      {t.risk_level && <RiskBadge level={t.risk_level as RiskLevel} />}
                      <span className="text-text-muted text-[10px]">{formatDistanceToNow(new Date(t.created_at), { addSuffix: true })}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Live WS feed — only shown when there's live data */}
      {liveLog.length > 0 && (
        <div className="bg-card p-5">
          <div className="flex items-center gap-2 mb-4">
            <p className="text-text-muted text-xs font-semibold uppercase tracking-widest">Live Transaction Feed</p>
            <span className="w-2 h-2 rounded-full bg-safe pulse-dot" />
            <span className="text-safe text-[10px] font-semibold">LIVE</span>
          </div>
          <div className="space-y-1 max-h-48 overflow-y-auto">
            {liveLog.map((item, i) => (
              <div key={i} className="flex items-center justify-between py-1.5 text-xs fade-in">
                <span className="text-text-muted font-mono">{item.id?.slice(0, 8)}…</span>
                <span className="font-display text-text-primary">{item.amount} {item.currency}</span>
                <span className="text-text-muted">{item.sender_account}</span>
                <RiskBadge level={item.risk_level} />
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
