import { useEffect, useRef, useState } from "react";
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
  BarChart3,
  FlaskConical,
  Upload,
  FileSpreadsheet,
  Beaker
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
import type { EvaluationBundle, MultiBundleEvaluationReport } from "../types";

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
  const [bundles, setBundles] = useState<EvaluationBundle[]>([]);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [rollingBack, setRollingBack] = useState<string | null>(null);
  const [retrainMsg, setRetrainMsg] = useState("");
  const [evaluationFile, setEvaluationFile] = useState<File | null>(null);
  const [selectedBundles, setSelectedBundles] = useState<string[]>([]);
  const [evaluationSample, setEvaluationSample] = useState("5000");
  const [evaluating, setEvaluating] = useState(false);
  const [evaluationReport, setEvaluationReport] = useState<MultiBundleEvaluationReport | null>(null);
  const [evaluationError, setEvaluationError] = useState("");
  const evalFileRef = useRef<HTMLInputElement>(null);

  async function fetchData() {
    setLoading(true);
    try {
      const [pRes, hRes, bRes] = await Promise.all([
        modelsApi.performance(),
        modelsApi.history(),
        modelsApi.evaluationBundles(),
      ]);
      setData(pRes.data);
      setHistory(hRes.data);
      setBundles(bRes.data);
      setSelectedBundles((prev) => prev.length > 0 ? prev : (bRes.data.filter((bundle: EvaluationBundle) => bundle.is_active).map((bundle: EvaluationBundle) => bundle.path)));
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

  function toggleBundle(path: string) {
    setSelectedBundles((prev) =>
      prev.includes(path) ? prev.filter((item) => item !== path) : [...prev, path]
    );
  }

  async function runEvaluation() {
    if (!evaluationFile) {
      setEvaluationError("Choose a labeled or unlabeled CSV/TSV file first.");
      return;
    }
    if (selectedBundles.length === 0) {
      setEvaluationError("Select at least one model bundle to compare.");
      return;
    }
    setEvaluating(true);
    setEvaluationError("");
    try {
      const sampleValue = Number(evaluationSample);
      const res = await modelsApi.evaluate(
        evaluationFile,
        selectedBundles,
        Number.isFinite(sampleValue) && sampleValue > 0 ? sampleValue : undefined,
        15
      );
      setEvaluationReport(res.data);
    } catch (err: any) {
      setEvaluationError(err?.response?.data?.detail || "Evaluation failed.");
    } finally {
      setEvaluating(false);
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
        <div className="px-6 py-6 space-y-6">
          {/* Compact Model Status Strip */}
          <div className="border border-border">
            <div className="grid grid-cols-2 xl:grid-cols-4">
              {modelStatus.map((m) => (
                <div key={m.name} className="px-5 py-4 border-r border-border last:border-r-0 flex items-center gap-4">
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

          {/* Classifier Performance + Training & Scalability */}
          <div>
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
                    <div key={label} className="p-3 text-center border border-border">
                      <p className={clsx("font-display text-xl mb-0.5", color)}>
                        {value != null ? (value * 100).toFixed(1) : "-"}%
                      </p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest">{label}</p>
                    </div>
                  ))}
                </div>
                <div className="mt-4 pt-4 border-t border-border flex items-center justify-between">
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
              <div className="xl:border-l xl:border-border xl:pl-8">
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5 flex items-center gap-2">
                  <RefreshCw size={14} className="text-safe" /> Training & Scalability
                </h3>
                {data?.training_summary && (
                  <div className="grid grid-cols-2 gap-3 mb-5">
                    <div className="p-3 border border-border">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.real_fraud_count ?? 0).toLocaleString()}</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Fraud Samples</p>
                    </div>
                    <div className="p-3 border border-border">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.real_legit_count ?? 0).toLocaleString()}</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Legit Samples</p>
                    </div>
                    <div className="p-3 border border-border">
                      <p className="font-display text-lg text-text-primary">{(data.training_summary.real_samples ?? 0).toLocaleString()}</p>
                      <p className="text-[9px] font-bold text-text-muted uppercase tracking-widest mt-0.5">Total Annotated</p>
                    </div>
                    <div className="p-3 border border-border">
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
                  className="w-full py-2.5 bg-fraud text-white text-[10px] font-bold uppercase tracking-widest hover:bg-[#cc0f22] transition-all disabled:opacity-50 flex items-center justify-center gap-2"
                >
                  <RefreshCw size={14} className={retraining ? "animate-spin" : ""} />
                  {retraining ? "Processing..." : "Force Background Retrain"}
                </button>
                {retrainMsg && <p className="text-xs text-safe mt-2 text-center">{retrainMsg}</p>}
              </div>
            </div>
          </div>

          {/* Feature Importance + Version History */}
          <div>
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              {/* Feature Importance */}
              <div>
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5">Top Decision Factors</h3>
                <div className="h-[280px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={featureData} layout="vertical" margin={{ left: 10, right: 30 }}>
                      <XAxis type="number" hide />
                      <YAxis dataKey="name" type="category" tick={{fill: '#888', fontSize: 10}} width={90} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={{background: '#fff', border: '1px solid #e5e5e5', fontSize: 10, borderRadius: 0}} />
                      <Bar dataKey="value" fill="#E8192C" barSize={12} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Version History */}
              <div className="xl:col-span-2 xl:border-l xl:border-border xl:pl-6">
                <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5 flex items-center justify-between">
                  Model Version History
                  <span className="text-[9px] text-text-muted">Last 10 Runs</span>
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-border">
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted">Tag</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted">Timestamp</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted text-center">Samples</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted text-center">AUC</th>
                        <th className="py-3 px-2 text-[9px] font-bold uppercase text-text-muted text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.map((v, i) => (
                        <tr key={v.version} className="border-b border-border text-xs">
                          <td className="py-3 px-2 font-mono text-text-primary">
                            {v.version.slice(0, 15)}
                            {i === 0 && <span className="ml-2 text-[8px] text-safe font-bold">ACTIVE</span>}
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

          <div className="border-t border-border pt-8">
            <div className="flex items-center gap-2 mb-2">
              <FlaskConical size={16} className="text-fraud" />
              <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted">Pilot Evaluation Lab</h3>
            </div>
            <p className="text-sm text-text-secondary max-w-3xl mb-6 leading-relaxed">
              Upload a real transaction CSV or TSV and compare available model bundles in shadow mode. This is the safest
              stakeholder workflow: no blocking, no live decisions, just measurable evidence of how each bundle behaves on the same sample.
            </p>

            <div className="grid grid-cols-1 xl:grid-cols-[0.95fr_1.05fr] gap-8">
              <div>
                <div className="border border-border p-5">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">1. Select Bundles</p>
                  <div className="space-y-3 mb-5">
                    {bundles.map((bundle) => (
                      <label key={bundle.path} className="flex items-start gap-3 border border-border px-4 py-3 cursor-pointer hover:bg-[#F9FAFB]">
                        <input
                          type="checkbox"
                          checked={selectedBundles.includes(bundle.path)}
                          onChange={() => toggleBundle(bundle.path)}
                          className="mt-1"
                        />
                        <div className="min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-sm font-semibold text-text-primary">{bundle.name}</span>
                            {bundle.is_active && <span className="text-[9px] font-bold uppercase tracking-widest text-safe">Active</span>}
                          </div>
                          <p className="text-[11px] text-text-secondary font-mono mt-1">
                            {bundle.version_tag || "unknown"} · {bundle.training_mode || "unknown"}
                          </p>
                          <p className="text-[11px] text-text-muted mt-1">
                            trained_on {(bundle.trained_on ?? 0).toLocaleString()} · real {(bundle.real_samples ?? 0).toLocaleString()} · synthetic {(bundle.synthetic_samples ?? 0).toLocaleString()}
                          </p>
                        </div>
                      </label>
                    ))}
                  </div>

                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">2. Upload Dataset</p>
                  <div
                    onClick={() => evalFileRef.current?.click()}
                    className="border border-dashed border-border p-6 text-center cursor-pointer hover:border-[#1A1A1A] transition-colors"
                  >
                    <Upload size={20} className="mx-auto mb-2 text-text-muted" />
                    <p className="text-sm text-text-primary">{evaluationFile ? evaluationFile.name : "Choose a CSV or TSV evaluation file"}</p>
                    <p className="text-[11px] text-text-muted mt-1">Include `is_fraud` if you want precision/recall metrics.</p>
                    <input
                      ref={evalFileRef}
                      type="file"
                      accept=".csv,.tsv"
                      className="hidden"
                      onChange={(e) => setEvaluationFile(e.target.files?.[0] || null)}
                    />
                  </div>

                  <div className="mt-5">
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-2">3. Sample Size</label>
                    <input
                      value={evaluationSample}
                      onChange={(e) => setEvaluationSample(e.target.value)}
                      placeholder="5000"
                      className="w-full border border-border px-3 py-2 text-sm text-text-primary bg-transparent"
                    />
                  </div>

                  <button
                    onClick={runEvaluation}
                    disabled={evaluating}
                    className="mt-5 w-full py-3 bg-fraud text-white text-[10px] font-bold uppercase tracking-widest hover:bg-[#cc0f22] transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    {evaluating ? <RefreshCw size={14} className="animate-spin" /> : <Beaker size={14} />}
                    {evaluating ? "Running Evaluation..." : "Run Shadow Evaluation"}
                  </button>

                  {evaluationError && (
                    <div className="mt-4 text-xs text-fraud border border-fraud/30 px-3 py-2">
                      {evaluationError}
                    </div>
                  )}
                </div>
              </div>

              <div>
                <div className="border border-border p-5 min-h-[420px]">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">Evaluation Output</p>
                  {!evaluationReport ? (
                    <div className="h-full flex items-center justify-center text-center text-sm text-text-muted">
                      Upload a dataset to generate a stakeholder-safe shadow report across the selected bundles.
                    </div>
                  ) : (
                    <div className="space-y-6">
                      <div className="flex items-center gap-3 text-xs text-text-secondary border-b border-border pb-4">
                        <FileSpreadsheet size={14} className="text-text-muted" />
                        <span>{evaluationReport.dataset.rows.toLocaleString()} rows</span>
                        <span>·</span>
                        <span>{evaluationReport.dataset.labeled_rows.toLocaleString()} labeled</span>
                      </div>

                      {evaluationReport.bundle_reports.map((report) => {
                        const shadow = report.evaluation_metrics?.shadow_high_risk;
                        return (
                          <div key={report.bundle.path} className="border border-border">
                            <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-3">
                              <div>
                                <p className="text-sm font-semibold text-text-primary">
                                  {report.bundle.version_tag || "unknown"} · {report.bundle.training_mode || "unknown"}
                                </p>
                                <p className="text-[11px] text-text-muted mt-1">
                                  mean score {report.score_summary.mean_score.toFixed(3)} · high {(report.score_summary.high_rate * 100).toFixed(1)}% · critical {(report.score_summary.critical_rate * 100).toFixed(1)}%
                                </p>
                              </div>
                            </div>
                            <div className="p-4 grid grid-cols-2 gap-3 text-xs">
                              <div className="border border-border p-3">
                                <p className="text-text-muted uppercase tracking-widest text-[9px] mb-1">Shadow Precision</p>
                                <p className="font-display text-lg text-text-primary">{shadow?.precision != null ? (shadow.precision * 100).toFixed(1) : "-"}%</p>
                              </div>
                              <div className="border border-border p-3">
                                <p className="text-text-muted uppercase tracking-widest text-[9px] mb-1">Shadow Recall</p>
                                <p className="font-display text-lg text-text-primary">{shadow?.recall != null ? (shadow.recall * 100).toFixed(1) : "-"}%</p>
                              </div>
                              <div className="border border-border p-3">
                                <p className="text-text-muted uppercase tracking-widest text-[9px] mb-1">F1</p>
                                <p className="font-display text-lg text-text-primary">{shadow?.f1 != null ? (shadow.f1 * 100).toFixed(1) : "-"}%</p>
                              </div>
                              <div className="border border-border p-3">
                                <p className="text-text-muted uppercase tracking-widest text-[9px] mb-1">Alerts / 1000</p>
                                <p className="font-display text-lg text-text-primary">{shadow?.alerts_per_1000 != null ? shadow.alerts_per_1000.toFixed(1) : "-"}</p>
                              </div>
                            </div>
                            <div className="px-4 pb-4">
                              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-2">Top Reasons</p>
                              <div className="flex flex-wrap gap-2">
                                {report.top_reasons.slice(0, 6).map((reason) => (
                                  <span key={reason.reason} className="px-2 py-1 border border-border text-[11px] text-text-secondary">
                                    {reason.reason} ({reason.count})
                                  </span>
                                ))}
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
