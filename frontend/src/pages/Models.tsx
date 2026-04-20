import { useEffect, useState } from "react";
import { modelsApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { Brain, CheckCircle, XCircle, RefreshCw } from "lucide-react";
import clsx from "clsx";

interface ModelMetrics {
  precision?: number;
  recall?: number;
  f1?: number;
  auc?: number;
}

interface PerformanceData {
  model_version: string;
  loaded_at: string;
  training_summary?: {
    trained_on: number;
    fraud_rate: number;
    community_samples: number;
    community_reports_used: number;
  };
  fraud_classifier: {
    is_loaded: boolean;
    metrics: ModelMetrics;
    feature_importance: Record<string, number>;
  };
  anomaly_detector: {
    is_loaded: boolean;
    metrics: { anomaly_rate?: number; mean_anomaly_score?: number };
  };
  behavioral_model: { is_loaded: boolean };
  graph_analyzer: { is_loaded: boolean; node_count: number; edge_count: number };
}

export function Models() {
  const [data, setData] = useState<PerformanceData | null>(null);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [retrainMsg, setRetrainMsg] = useState("");

  async function fetchPerf() {
    setLoading(true);
    try {
      const res = await modelsApi.performance();
      setData(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchPerf(); }, []);

  async function triggerRetrain() {
    setRetraining(true);
    setRetrainMsg("");
    try {
      await modelsApi.retrain();
      setRetrainMsg("Retraining started in background. Models will reload automatically.");
    } catch {
      setRetrainMsg("Failed to start retraining. Check admin permissions.");
    } finally {
      setRetraining(false);
    }
  }

  const featureData = data
    ? Object.entries(data.fraud_classifier.feature_importance || {})
        .map(([name, value]) => ({ name: name.replace(/_/g, " "), value: Math.round(value * 10000) / 100 }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 12)
    : [];

  const metrics = data?.fraud_classifier.metrics ?? {};

  return (
    <div className="fade-in">
      <Header title="ML Models" subtitle="Model performance and health monitoring" />

      {loading ? (
        <PageLoader />
      ) : (
        <>
          {/* Model status grid */}
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 mb-8">
            {[
              {
                name: "Fraud Classifier",
                subtitle: "XGBoost — Binary Classification",
                loaded: data?.fraud_classifier.is_loaded,
                extra: `v${data?.model_version}`,
              },
              {
                name: "Anomaly Detector",
                subtitle: "Isolation Forest — Unsupervised",
                loaded: data?.anomaly_detector.is_loaded,
                extra: `${((data?.anomaly_detector.metrics.anomaly_rate ?? 0) * 100).toFixed(1)}% anomaly rate`,
              },
              {
                name: "Behavioral Model",
                subtitle: "Elliptic Envelope — Baseline Deviation",
                loaded: data?.behavioral_model.is_loaded,
                extra: "Account takeover detection",
              },
              {
                name: "Graph Analyzer",
                subtitle: "NetworkX — Fraud Ring Detection",
                loaded: data?.graph_analyzer.is_loaded,
                extra: `${data?.graph_analyzer.node_count ?? 0} nodes · ${data?.graph_analyzer.edge_count ?? 0} edges`,
              },
            ].map((m) => (
              <div key={m.name} className="bg-card p-5">
                <div className="flex items-start justify-between mb-3">
                  <Brain size={18} className="text-text-muted" />
                  {m.loaded ? (
                    <div className="flex items-center gap-1 text-safe text-xs font-semibold">
                      <CheckCircle size={12} /> LOADED
                    </div>
                  ) : (
                    <div className="flex items-center gap-1 text-fraud text-xs font-semibold">
                      <XCircle size={12} /> NOT LOADED
                    </div>
                  )}
                </div>
                <p className="font-semibold text-text-primary text-sm mb-1">{m.name}</p>
                <p className="text-[11px] text-text-muted mb-2">{m.subtitle}</p>
                <p className="text-[10px] text-text-muted font-medium">{m.extra}</p>
              </div>
            ))}
          </div>

          {/* Classifier metrics */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 mb-4">
            <div className="bg-card p-5">
              <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-4">Classifier Performance</p>
              <div className="grid grid-cols-4 gap-3">
                {[
                  { label: "Precision", value: metrics.precision, color: "#1565C0" },
                  { label: "Recall", value: metrics.recall, color: "#00CC6A" },
                  { label: "F1 Score", value: metrics.f1, color: "#FFB300" },
                  { label: "AUC-ROC", value: metrics.auc, color: "#E8192C" },
                ].map(({ label, value, color }) => (
                  <div key={label} className="bg-elevated px-3 py-3 text-center">
                    <p
                      className="font-display text-3xl"
                      style={{ color }}
                    >
                      {value != null ? (value * 100).toFixed(1) : "—"}
                    </p>
                    <p className="text-[10px] text-text-muted uppercase tracking-wider mt-1">{label}</p>
                  </div>
                ))}
              </div>
              {data?.loaded_at && (
                <p className="text-[10px] text-text-muted mt-4">
                  Last loaded: {new Date(data.loaded_at).toLocaleString()}
                </p>
              )}
            </div>

            {/* Retrain */}
            <div className="bg-card p-5">
              <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-4">Model Retraining</p>

              {data?.training_summary && (
                <div className="grid grid-cols-2 gap-2 mb-4">
                  <div className="bg-elevated px-3 py-2">
                    <p className="font-display text-text-primary text-lg">{(data.training_summary.trained_on ?? 0).toLocaleString()}</p>
                    <p className="text-[10px] text-text-muted uppercase tracking-wider">Training Samples</p>
                  </div>
                  <div className="bg-elevated px-3 py-2">
                    <p className="font-display text-text-primary text-lg">{((data.training_summary.fraud_rate ?? 0) * 100).toFixed(1)}%</p>
                    <p className="text-[10px] text-text-muted uppercase tracking-wider">Fraud Rate</p>
                  </div>
                  <div className={clsx("px-3 py-2", (data.training_summary.community_reports_used ?? 0) > 0 ? "bg-safe/10 border border-safe/20" : "bg-elevated")}>
                    <p className={clsx("font-display text-lg", (data.training_summary.community_reports_used ?? 0) > 0 ? "text-safe" : "text-text-primary")}>
                      {data.training_summary.community_reports_used ?? 0}
                    </p>
                    <p className="text-[10px] text-text-muted uppercase tracking-wider">Community Reports Used</p>
                  </div>
                  <div className={clsx("px-3 py-2", (data.training_summary.community_samples ?? 0) > 0 ? "bg-safe/10 border border-safe/20" : "bg-elevated")}>
                    <p className={clsx("font-display text-lg", (data.training_summary.community_samples ?? 0) > 0 ? "text-safe" : "text-text-primary")}>
                      {(data.training_summary.community_samples ?? 0).toLocaleString()}
                    </p>
                    <p className="text-[10px] text-text-muted uppercase tracking-wider">Community-Derived Samples</p>
                  </div>
                </div>
              )}

              <p className="text-xs text-text-secondary mb-4 leading-relaxed">
                Retraining incorporates verified community scam reports — each report generates up to 250 fraud samples teaching the model real Zambian fraud patterns.
              </p>

              {retrainMsg && (
                <div className="bg-elevated text-text-secondary text-xs px-3 py-2 mb-4 font-medium">
                  {retrainMsg}
                </div>
              )}
              <button
                onClick={triggerRetrain}
                disabled={retraining}
                className="flex items-center gap-2 px-5 py-3 bg-fraud text-white text-xs font-semibold uppercase tracking-widest hover:bg-[#cc0f22] transition-colors disabled:opacity-50"
              >
                <RefreshCw size={14} className={retraining ? "animate-spin" : ""} />
                {retraining ? "Starting..." : "Retrain with Community Data"}
              </button>
            </div>
          </div>

          {/* Feature importance */}
          {featureData.length > 0 && (
            <div className="bg-card p-5">
              <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-4">Feature Importance — XGBoost Classifier</p>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={featureData} layout="vertical" margin={{ left: 60, right: 20 }}>
                  <CartesianGrid strokeDasharray="2 4" stroke="#1C1C1C" horizontal={false} />
                  <XAxis
                    type="number"
                    tick={{ fill: "#555", fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(v) => `${v}%`}
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    tick={{ fill: "#888", fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                    width={100}
                  />
                  <Tooltip
                    contentStyle={{ background: "#161616", border: "1px solid #222", borderRadius: 0 }}
                    labelStyle={{ color: "#888", fontSize: 11 }}
                    formatter={(v: number) => [`${v}%`, "Importance"]}
                  />
                  <Bar dataKey="value" fill="#E8192C" radius={0} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </>
      )}
    </div>
  );
}
