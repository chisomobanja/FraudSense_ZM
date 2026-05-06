import { useEffect, useState } from "react";
import { modelsApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { 
  Brain, 
  CheckCircle, 
  XCircle, 
  RefreshCw,
  Activity,
  ShieldCheck,
  Zap,
  BarChart3
} from "lucide-react";
import { 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer 
} from "recharts";
import clsx from "clsx";

interface PerformanceData {
  model_version: string;
  loaded_at: string;
  training_summary?: {
    trained_on: number;
    fraud_rate: number;
    real_samples: number;
    real_fraud_count: number;
    real_legit_count: number;
  };
  fraud_classifier: {
    is_loaded: boolean;
    metrics: { precision: number; recall: number; f1: number; auc: number };
    feature_importance: Record<string, number>;
  };
  anomaly_detector: { is_loaded: boolean; metrics: { anomaly_rate: number } };
  behavioral_model: { is_loaded: boolean };
  graph_analyzer: { is_loaded: boolean; node_count: number; edge_count: number };
}

interface ModelVersion {
  version: string;
  timestamp: string;
  samples: number;
  accuracy: number;
  manifest: Record<string, string>;
}

export function Models() {
  const [data, setData] = useState<PerformanceData | null>(null);
  const [history, setHistory] = useState<ModelVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [rollingBack, setRollingBack] = useState<string | null>(null);
  const [retrainMsg, setRetrainMsg] = useState("");

  async function fetchData() {
    setLoading(true);
    try {
      const [pRes, hRes] = await Promise.all([
        modelsApi.performance(),
        modelsApi.history()
      ]);
      setData(pRes.data);
      setHistory(hRes.data);
    } catch (err) {
      console.error("Failed to fetch model data", err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchData(); }, []);

  async function triggerRetrain() {
    setRetraining(true);
    try {
      await modelsApi.retrain();
      setRetrainMsg("Retraining started in background...");
      setTimeout(() => setRetrainMsg(""), 5000);
    } catch (err) {
      setRetrainMsg("Failed to start retraining.");
    } finally {
      setRetraining(false);
    }
  }

  async function handleRollback(version: string) {
    if (!confirm(`Are you sure you want to rollback to version ${version}?`)) return;
    setRollingBack(version);
    try {
      await modelsApi.rollback(version);
      await fetchData();
    } catch (err) {
      alert("Rollback failed.");
    } finally {
      setRollingBack(null);
    }
  }

  const featureData = data
    ? Object.entries(data.fraud_classifier.feature_importance || {})
        .map(([name, value]) => ({ name: name.replace(/_/g, " "), value: Math.round(value * 10000) / 100 }))
        .sort((a, b) => b.value - a.value)
        .slice(0, 10)
    : [];

  const metrics = data?.fraud_classifier.metrics ?? { precision: 0, recall: 0, f1: 0, auc: 0 };

  const modelStatus = [
    { name: "Fraud Classifier", subtitle: "XGBoost Supervised", loaded: data?.fraud_classifier.is_loaded, extra: `v${data?.model_version || "1.0.0"}`, icon: ShieldCheck },
    { name: "Anomaly Detector", subtitle: "Isolation Forest", loaded: data?.anomaly_detector.is_loaded, extra: `${((data?.anomaly_detector.metrics.anomaly_rate ?? 0) * 100).toFixed(1)}% rate`, icon: Activity },
    { name: "Behavioral Model", subtitle: "Baseline Deviation", loaded: data?.behavioral_model.is_loaded, extra: "Active Monitoring", icon: Zap },
    { name: "Graph Analyzer", subtitle: "NetworkX Ring Detection", loaded: data?.graph_analyzer.is_loaded, extra: `${data?.graph_analyzer.node_count ?? 0} nodes`, icon: BarChart3 },
  ];

  return (
    <div className="fade-in pb-10">
      <Header title="ML Models" subtitle="Enterprise model performance and versioning" />

      {loading ? (
        <PageLoader />
      ) : (
        <div className="px-6">
          {/* Compact Model Status Strip — single card with inline items */}
          <div className="bg-card mb-6">
            <div className="grid grid-cols-2 xl:grid-cols-4 divide-x divide-elevated">
              {modelStatus.map((m) => (
                <div key={m.name} className="px-5 py-4 flex items-center gap-4">
                  <m.icon size={18} className="text-text-muted shrink-0" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between mb-0.5">
                      <p className="font-bold text-text-primary text-xs truncate">{m.name}</p>
                      {m.loaded ? (
                        <span className="flex items-center gap-1 text-safe text-[9px] font-bold uppercase shrink-0">
                          <CheckCircle size={10} /> Live
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-fraud text-[9px] font-bold uppercase shrink-0">
                          <XCircle size={10} /> Off
                        </span>
                      )}
                    </div>
                    <p className="text-[9px] text-text-muted uppercase tracking-wider">{m.subtitle}</p>
                    <p className="text-[10px] text-text-primary font-mono mt-1">{m.extra}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Combined: Classifier Performance + Training & Scalability — single card */}
          <div className="bg-card p-6 border border-elevated mb-6">
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
              {/* Classifier Performance */}
              <div>
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5 flex items-center gap-2">
                  <Activity size={14} className="text-fraud" /> Classifier Performance
                </h3>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  {[
                    { label: "Precision", value: metrics.precision, color: "text-blue-500" },
                    { label: "Recall", value: metrics.recall, color: "text-safe" },
                    { label: "F1 Score", value: metrics.f1, color: "text-warning" },
                    { label: "AUC-ROC", value: metrics.auc, color: "text-fraud" },
                  ].map(({ label, value, color }) => (
                    <div key={label} className="bg-elevated/40 p-3 text-center">
                      <p className={clsx("font-display text-xl mb-0.5", color)}>
                        {value != null ? (value * 100).toFixed(1) : "-"}%
                      </p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest">{label}</p>
                    </div>
                  ))}
                </div>
                <div className="mt-4 pt-4 border-t border-elevated flex items-center justify-between">
                  <div className="flex flex-col">
                    <span className="text-[9px] font-bold text-text-muted uppercase tracking-widest">Active Model</span>
                    <span className="text-xs text-text-primary font-mono">{data?.model_version || "v1.0.0_default"}</span>
                  </div>
                  <div className="flex flex-col text-right">
                    <span className="text-[9px] font-bold text-text-muted uppercase tracking-widest">Last Loaded</span>
                    <span className="text-xs text-text-primary">{data?.loaded_at ? new Date(data.loaded_at).toLocaleString() : "System Startup"}</span>
                  </div>
                </div>
              </div>

              {/* Training & Scalability */}
              <div className="xl:border-l xl:border-elevated xl:pl-8">
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5 flex items-center gap-2">
                  <RefreshCw size={14} className="text-safe" /> Training & Scalability
                </h3>
                {data?.training_summary && (
                  <div className="grid grid-cols-2 gap-3 mb-5">
                    <div className="bg-elevated/40 p-3 border-l-2 border-fraud">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.real_fraud_count ?? 0).toLocaleString()}</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Fraud Samples</p>
                    </div>
                    <div className="bg-elevated/40 p-3 border-l-2 border-safe">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.real_legit_count ?? 0).toLocaleString()}</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Legit Samples</p>
                    </div>
                    <div className="bg-elevated/40 p-3">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.real_samples ?? 0).toLocaleString()}</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Total Annotated</p>
                    </div>
                    <div className="bg-elevated/40 p-3">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.fraud_rate * 100).toFixed(1)}%</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Fraud Density</p>
                    </div>
                  </div>
                )}
                <p className="text-xs text-text-secondary mb-5 leading-relaxed">
                  Retraining is automatically throttled and capped at the last 20,000 samples to ensure real-time performance.
                </p>
                <button
                  onClick={triggerRetrain}
                  disabled={retraining}
                  className="w-full py-2.5 bg-fraud text-white text-[10px] font-bold uppercase tracking-widest hover:bg-[#cc0f22] transition-all disabled:opacity-50 flex items-center justify-center gap-2 shadow-lg shadow-fraud/20"
                >
                  <RefreshCw size={14} className={retraining ? "animate-spin" : ""} />
                  {retraining ? "Processing..." : "Force Background Retrain"}
                </button>
                {retrainMsg && <p className="text-xs text-safe mt-2 text-center">{retrainMsg}</p>}
              </div>
            </div>
          </div>

          {/* Combined: Feature Importance + Version History — single card */}
          <div className="bg-card p-6 border border-elevated">
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              {/* Feature Importance */}
              <div>
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5">Top Decision Factors</h3>
                <div className="h-[280px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={featureData} layout="vertical" margin={{ left: 10, right: 30 }}>
                      <XAxis type="number" hide />
                      <YAxis dataKey="name" type="category" tick={{fill: '#888', fontSize: 10}} width={90} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={{background: '#161616', border: '1px solid #333', fontSize: 10}} />
                      <Bar dataKey="value" fill="#E8192C" radius={[0, 4, 4, 0]} barSize={12} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Version History */}
              <div className="xl:col-span-2 xl:border-l xl:border-elevated xl:pl-6">
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5 flex items-center justify-between">
                  Model Version History
                  <span className="text-[9px] bg-elevated px-2 py-0.5 text-text-muted">Last 10 Runs</span>
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-elevated">
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted">Tag</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted">Timestamp</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted text-center">Samples</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted text-center">AUC</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.map((v, i) => (
                        <tr key={v.version} className={clsx("border-b border-elevated/50 text-xs", i === 0 && "bg-safe/5")}>
                          <td className="py-3 px-2 font-mono text-text-primary">
                            {v.version.slice(0, 15)}
                            {i === 0 && <span className="ml-2 text-[8px] bg-safe text-white px-1 font-bold rounded-sm">ACTIVE</span>}
                          </td>
                          <td className="py-3 px-2 text-text-secondary text-[11px]">{new Date(v.timestamp).toLocaleString()}</td>
                          <td className="py-3 px-2 text-text-secondary text-center">{v.samples.toLocaleString()}</td>
                          <td className="py-3 px-2 text-text-secondary text-center">{(v.accuracy * 100).toFixed(1)}%</td>
                          <td className="py-3 px-2 text-right">
                            {i !== 0 && (
                              <button 
                                disabled={!!rollingBack}
                                onClick={() => handleRollback(v.version)}
                                className="text-fraud hover:text-white hover:bg-fraud px-3 py-1 border border-fraud/30 text-[9px] font-bold uppercase tracking-wider transition-all disabled:opacity-30"
                              >
                                {rollingBack === v.version ? "..." : "Rollback"}
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                      {history.length === 0 && (
                        <tr>
                          <td colSpan={5} className="py-12 text-center text-text-muted italic text-xs">No historical versions available yet.</td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
