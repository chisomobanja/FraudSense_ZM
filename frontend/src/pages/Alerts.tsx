import { useEffect, useState } from "react";
import { alertsApi } from "../services/api";
import { Alert, AlertStatus } from "../types";
import { Header } from "../components/Layout/Header";
import { RiskBadge } from "../components/Common/RiskBadge";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { CheckCircle, XCircle, AlertTriangle, ChevronDown, ChevronUp } from "lucide-react";
import clsx from "clsx";

const STATUS_CONFIG: Record<AlertStatus, { label: string; color: string }> = {
  open: { label: "OPEN", color: "text-fraud" },
  investigating: { label: "INVESTIGATING", color: "text-warning" },
  resolved_fraud: { label: "CONFIRMED FRAUD", color: "text-fraud" },
  resolved_false_positive: { label: "FALSE POSITIVE", color: "text-safe" },
  escalated: { label: "ESCALATED", color: "text-[#FF5722]" },
};

const ALERT_TYPE_LABELS: Record<string, string> = {
  high_risk_transaction: "High Risk",
  velocity_breach: "Velocity Breach",
  anomaly_detected: "Anomaly",
  account_takeover: "Account Takeover",
  fraud_ring: "Fraud Ring",
  unusual_location: "Unusual Location",
  device_mismatch: "Device Mismatch",
  large_transaction: "Large Txn",
};

export function Alerts() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [resolving, setResolving] = useState<string | null>(null);
  const [resolutionNote, setResolutionNote] = useState("");

  async function fetchAlerts() {
    setLoading(true);
    try {
      const res = await alertsApi.list({ limit: 100, status: statusFilter || undefined });
      setAlerts(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchAlerts(); }, [statusFilter]);

  async function resolveAlert(id: string, isFraud: boolean) {
    try {
      await alertsApi.resolve(id, {
        status: isFraud ? "resolved_fraud" : "resolved_false_positive",
        resolution_note: resolutionNote || undefined,
        is_fraud_confirmed: isFraud,
      });
      setResolving(null);
      setResolutionNote("");
      fetchAlerts();
    } catch {}
  }

  const openCount = alerts.filter((a) => a.status === "open").length;

  return (
    <div className="fade-in">
      <Header
        title="Alert Queue"
        subtitle={`${openCount} open alerts requiring review`}
      />

      {/* Filters */}
      <div className="flex gap-1 mb-6">
        {["", "open", "investigating", "resolved_fraud", "resolved_false_positive"].map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
              statusFilter === s ? "bg-fraud text-white" : "bg-elevated text-text-muted hover:text-text-primary"
            )}
          >
            {s ? s.replace(/_/g, " ") : "All"}
          </button>
        ))}
      </div>

      {loading ? (
        <PageLoader />
      ) : (
        <div className="space-y-1">
          {alerts.length === 0 && (
            <div className="text-center py-16 text-text-muted">
              <AlertTriangle size={32} className="mx-auto mb-3 opacity-30" />
              <p className="font-medium">No alerts found</p>
            </div>
          )}
          {alerts.map((alert) => {
            const expanded = expandedId === alert.id;
            const cfg = STATUS_CONFIG[alert.status];
            const fraudPct = Math.round(alert.fraud_score * 100);
            const scoreColor = fraudPct >= 85 ? "#E8192C" : fraudPct >= 75 ? "#FF5722" : fraudPct >= 45 ? "#FFB300" : "#00CC6A";

            return (
              <div key={alert.id} className={clsx("bg-card overflow-hidden", expanded && "ring-1 ring-fraud")}>
                {/* Alert header */}
                <div
                  className="flex items-center gap-4 px-5 py-4 cursor-pointer hover:bg-elevated transition-colors"
                  onClick={() => setExpandedId(expanded ? null : alert.id)}
                >
                  {/* Priority indicator */}
                  <div
                    className="w-1 self-stretch shrink-0"
                    style={{ backgroundColor: alert.priority === 1 ? "#E8192C" : alert.priority === 2 ? "#FF5722" : "#FFB300" }}
                  />

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-xs font-semibold text-text-muted uppercase tracking-wider">
                        {ALERT_TYPE_LABELS[alert.alert_type] ?? alert.alert_type}
                      </span>
                      <span className={clsx("text-[10px] font-bold tracking-widest", cfg.color)}>
                        {cfg.label}
                      </span>
                    </div>
                    <p className="text-sm text-text-primary font-medium truncate">{alert.title}</p>
                  </div>

                  <div className="flex items-center gap-4 shrink-0">
                    <div className="text-right">
                      <p className="font-display text-lg" style={{ color: scoreColor }}>
                        {fraudPct}%
                      </p>
                      <p className="text-[10px] text-text-muted">fraud score</p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-text-muted">
                        {formatDistanceToNow(new Date(alert.created_at), { addSuffix: true })}
                      </p>
                    </div>
                    {expanded ? <ChevronUp size={14} className="text-text-muted" /> : <ChevronDown size={14} className="text-text-muted" />}
                  </div>
                </div>

                {/* Expanded detail */}
                {expanded && (
                  <div className="px-6 pb-5 pt-0 border-t border-border">
                    {alert.description && (
                      <p className="text-sm text-text-secondary mb-4 mt-4">{alert.description}</p>
                    )}

                    {alert.metadata && (
                      <div className="grid grid-cols-3 gap-3 mb-4">
                        {Object.entries(alert.metadata).slice(0, 6).map(([k, v]) => (
                          <div key={k} className="bg-elevated px-3 py-2">
                            <p className="text-[10px] text-text-muted uppercase tracking-wider">{k.replace(/_/g, " ")}</p>
                            <p className="text-sm text-text-primary font-medium mt-0.5">{String(v)}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    {alert.status === "open" || alert.status === "investigating" ? (
                      resolving === alert.id ? (
                        <div className="space-y-3">
                          <textarea
                            value={resolutionNote}
                            onChange={(e) => setResolutionNote(e.target.value)}
                            placeholder="Resolution note (optional)..."
                            rows={2}
                            className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none focus:ring-1 focus:ring-fraud resize-none placeholder:text-text-muted"
                          />
                          <div className="flex gap-2">
                            <button
                              onClick={() => resolveAlert(alert.id, true)}
                              className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors"
                            >
                              <CheckCircle size={13} /> Confirm Fraud
                            </button>
                            <button
                              onClick={() => resolveAlert(alert.id, false)}
                              className="flex items-center gap-2 px-4 py-2 bg-safe text-black text-xs font-semibold uppercase tracking-wider hover:opacity-90 transition-colors"
                            >
                              <XCircle size={13} /> False Positive
                            </button>
                            <button
                              onClick={() => setResolving(null)}
                              className="px-4 py-2 bg-elevated text-text-muted text-xs font-semibold hover:text-text-primary"
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      ) : (
                        <button
                          onClick={() => setResolving(alert.id)}
                          className="px-4 py-2 bg-elevated text-text-primary text-xs font-semibold uppercase tracking-wider hover:bg-border transition-colors"
                        >
                          Resolve Alert
                        </button>
                      )
                    ) : (
                      <div className="text-xs text-text-muted">
                        Resolved: {alert.resolution_note ?? "No note"}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
