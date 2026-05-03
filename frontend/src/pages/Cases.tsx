import { useEffect, useMemo, useState } from "react";
import { casesApi } from "../services/api";
import { Case, CasePriority, CaseStatus } from "../types";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { Plus, AlertCircle, Activity, FileText, Sigma, Link2, Clock3 } from "lucide-react";
import clsx from "clsx";

const PRIORITY_CONFIG: Record<CasePriority, { label: string; color: string; bg: string }> = {
  critical: { label: "CRITICAL", color: "text-white", bg: "bg-fraud" },
  high: { label: "HIGH", color: "text-white", bg: "bg-[#FF5722]" },
  medium: { label: "MEDIUM", color: "text-black", bg: "bg-warning" },
  low: { label: "LOW", color: "text-black", bg: "bg-safe" },
};

const STATUS_CONFIG: Record<CaseStatus, string> = {
  open: "text-fraud",
  investigating: "text-warning",
  pending_evidence: "text-[#9C27B0]",
  escalated: "text-[#FF5722]",
  closed_fraud: "text-text-muted",
  closed_cleared: "text-safe",
};

export function Cases() {
  const [cases, setCases] = useState<Case[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [newCase, setNewCase] = useState({ title: "", description: "", priority: "medium" });
  const [noteText, setNoteText] = useState<Record<string, string>>({});
  const [submittingNote, setSubmittingNote] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<Record<string, unknown>>({});
  const [analysisLoading, setAnalysisLoading] = useState<string | null>(null);
  const [analysisError, setAnalysisError] = useState<Record<string, string>>({});

  async function fetchCases() {
    setLoading(true);
    try {
      const res = await casesApi.list({ limit: 100, status: statusFilter || undefined });
      setCases(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchCases();
  }, [statusFilter]);

  useEffect(() => {
    if (!cases.length) {
      setSelectedId(null);
      return;
    }
    if (!selectedId || !cases.some((item) => item.id === selectedId)) {
      setSelectedId(cases[0].id);
    }
  }, [cases, selectedId]);

  async function createCase() {
    if (!newCase.title) return;
    try {
      await casesApi.create(newCase);
      setShowCreate(false);
      setNewCase({ title: "", description: "", priority: "medium" });
      fetchCases();
    } catch {}
  }

  async function addNote(caseId: string) {
    const content = noteText[caseId]?.trim();
    if (!content) return;
    setSubmittingNote(caseId);
    try {
      await casesApi.addNote(caseId, content);
      setNoteText((p) => ({ ...p, [caseId]: "" }));
      fetchCases();
    } finally {
      setSubmittingNote(null);
    }
  }

  async function updateStatus(caseId: string, status: CaseStatus) {
    await casesApi.update(caseId, { status });
    fetchCases();
  }

  async function runAnalysis(caseId: string) {
    setAnalysisLoading(caseId);
    setAnalysisError((p) => ({ ...p, [caseId]: "" }));
    try {
      const res = await casesApi.analyse(caseId);
      setAnalysis((p) => ({ ...p, [caseId]: res.data }));
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "Analysis failed";
      setAnalysisError((p) => ({ ...p, [caseId]: msg }));
    } finally {
      setAnalysisLoading(null);
    }
  }

  const selectedCase = useMemo(
    () => cases.find((item) => item.id === selectedId) ?? null,
    [cases, selectedId]
  );

  return (
    <div className="fade-in">
      <Header title="Cases" subtitle="Investigation workspace" />

      <div className="intel-page">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div className="flex gap-1 flex-wrap">
            {["", "open", "investigating", "pending_evidence", "escalated", "closed_fraud", "closed_cleared"].map((s) => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={clsx(
                  "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors border",
                  statusFilter === s ? "bg-fraud text-white border-fraud" : "bg-card text-text-muted border-border hover:text-text-primary"
                )}
              >
                {s ? s.replace(/_/g, " ") : "All"}
              </button>
            ))}
          </div>
          <button
            onClick={() => setShowCreate((p) => !p)}
            className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors"
          >
            <Plus size={14} /> New Case
          </button>
        </div>

        {showCreate && (
          <div className="intel-card p-5">
            <p className="intel-label mb-4">New Investigation Case</p>
            <div className="grid md:grid-cols-2 gap-3 mb-3">
              <input
                value={newCase.title}
                onChange={(e) => setNewCase((p) => ({ ...p, title: e.target.value }))}
                placeholder="Case title *"
                className="md:col-span-2 bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted border border-border"
              />
              <textarea
                value={newCase.description}
                onChange={(e) => setNewCase((p) => ({ ...p, description: e.target.value }))}
                placeholder="Description..."
                rows={2}
                className="md:col-span-2 bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud resize-none placeholder:text-text-muted border border-border"
              />
              <select
                value={newCase.priority}
                onChange={(e) => setNewCase((p) => ({ ...p, priority: e.target.value }))}
                className="bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud border border-border"
              >
                {["critical", "high", "medium", "low"].map((p) => (
                  <option key={p} value={p}>{p.toUpperCase()}</option>
                ))}
              </select>
            </div>
            <div className="flex gap-2">
              <button onClick={createCase} className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors">
                Create Case
              </button>
              <button onClick={() => setShowCreate(false)} className="px-4 py-2 bg-elevated text-text-muted text-xs font-semibold hover:text-text-primary border border-border">
                Cancel
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <PageLoader />
        ) : (
          <div className="grid grid-cols-1 xl:grid-cols-[360px_minmax(0,1fr)] gap-4">
            <div className="intel-card overflow-hidden">
              <div className="intel-card-header">
                <div>
                  <p className="intel-label">Case Queue</p>
                  <p className="text-[12px] text-text-secondary mt-1">{cases.length} investigations in view</p>
                </div>
                <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider">priority sort</span>
              </div>
              <div className="max-h-[calc(100vh-260px)] overflow-y-auto">
                {cases.length === 0 && (
                  <div className="text-center py-16 text-text-muted">
                    <AlertCircle size={32} className="mx-auto mb-3 opacity-30" />
                    <p>No cases found</p>
                  </div>
                )}
                {cases.map((c) => {
                  const pCfg = PRIORITY_CONFIG[c.priority] ?? PRIORITY_CONFIG.medium;
                  const isSelected = c.id === selectedId;
                  return (
                    <button
                      key={c.id}
                      onClick={() => setSelectedId(c.id)}
                      className={clsx(
                        "w-full text-left px-4 py-4 border-b border-border-subtle transition-colors",
                        isSelected ? "bg-elevated" : "hover:bg-elevated/70"
                      )}
                    >
                      <div className="flex items-center justify-between gap-3 mb-2">
                        <span className={clsx("text-[10px] font-bold tracking-widest px-1.5 py-0.5", pCfg.bg, pCfg.color)}>
                          {pCfg.label}
                        </span>
                        <span className="text-[10px] font-mono text-text-muted">{c.case_number}</span>
                      </div>
                      <p className="text-sm text-text-primary font-medium">{c.title}</p>
                      <div className="flex items-center justify-between gap-3 mt-3 text-[10px] font-mono">
                        <span className={clsx("uppercase", STATUS_CONFIG[c.status])}>{c.status.replace(/_/g, " ")}</span>
                        <span className="text-text-muted">{formatDistanceToNow(new Date(c.updated_at), { addSuffix: true })}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="intel-card overflow-hidden">
              {!selectedCase ? (
                <div className="p-10 text-center text-text-muted">
                  Select a case to open the investigation workspace.
                </div>
              ) : (
                <>
                  <div className="intel-card-header">
                    <div>
                      <p className="intel-label">Investigation Workspace</p>
                      <h2 className="text-xl text-text-primary font-semibold mt-2">{selectedCase.title}</h2>
                    </div>
                    <span className={clsx("text-[11px] font-mono uppercase tracking-widest", STATUS_CONFIG[selectedCase.status])}>
                      {selectedCase.status.replace(/_/g, " ")}
                    </span>
                  </div>

                  <div className="p-5 space-y-5">
                    <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
                      <MetricBox icon={Sigma} label="Transactions" value={selectedCase.transaction_count} />
                      <MetricBox icon={Link2} label="Suspects" value={selectedCase.suspect_accounts?.length ?? 0} />
                      <MetricBox icon={Clock3} label="Opened" value={formatDistanceToNow(new Date(selectedCase.created_at), { addSuffix: true })} />
                      <MetricBox
                        icon={FileText}
                        label="Exposure"
                        value={selectedCase.total_amount_at_risk ? `${selectedCase.total_amount_at_risk.toLocaleString()} ZMW` : "N/A"}
                      />
                    </div>

                    {selectedCase.description && (
                      <div className="intel-card p-4">
                        <p className="intel-label mb-2">Summary</p>
                        <p className="text-sm text-text-secondary leading-relaxed">{selectedCase.description}</p>
                      </div>
                    )}

                    <div className="grid grid-cols-1 xl:grid-cols-[1.25fr_0.75fr] gap-4">
                      <div className="space-y-4">
                        <div className="intel-card p-4">
                          <p className="intel-label mb-3">Case Controls</p>
                          <div className="flex gap-2 flex-wrap">
                            {(["investigating", "escalated", "closed_fraud", "closed_cleared"] as CaseStatus[]).map((s) => (
                              <button
                                key={s}
                                onClick={() => updateStatus(selectedCase.id, s)}
                                disabled={selectedCase.status === s}
                                className="px-3 py-1.5 bg-elevated text-text-muted text-[11px] font-semibold uppercase tracking-wider hover:text-text-primary disabled:opacity-30 transition-colors border border-border"
                              >
                                {s.replace(/_/g, " ")}
                              </button>
                            ))}
                          </div>
                        </div>

                        <div className="intel-card p-4">
                          <div className="flex items-center justify-between gap-3 mb-3">
                            <p className="intel-label">Analyst Augmentation</p>
                            <button
                              onClick={() => runAnalysis(selectedCase.id)}
                              disabled={analysisLoading === selectedCase.id}
                              className="flex items-center gap-2 px-4 py-2 bg-elevated text-text-secondary text-xs font-semibold uppercase tracking-wider hover:text-text-primary transition-colors disabled:opacity-50 border border-border"
                            >
                              <Activity size={13} className={analysisLoading === selectedCase.id ? "animate-pulse" : ""} />
                              {analysisLoading === selectedCase.id ? "Analysing..." : "Run Fraud Analysis"}
                            </button>
                          </div>

                          {analysisError[selectedCase.id] && (
                            <p className="mt-2 text-xs text-fraud">{analysisError[selectedCase.id]}</p>
                          )}

                          {analysis[selectedCase.id] ? (
                            <CaseAnalysisPanel result={analysis[selectedCase.id] as CaseAnalysisResult} />
                          ) : (
                            <p className="text-sm text-text-secondary leading-relaxed">
                              Generate a structured analyst brief to surface pattern classification, model signals, and recommended action.
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="space-y-4">
                        <div className="intel-card p-4">
                          <p className="intel-label mb-3">Connected Entities</p>
                          <div className="space-y-2">
                            {(selectedCase.suspect_accounts?.length ? selectedCase.suspect_accounts : ["No suspect accounts linked"]).map((acc) => (
                              <div key={acc} className="bg-elevated border border-border px-3 py-2 text-xs text-text-secondary font-mono">
                                {acc}
                              </div>
                            ))}
                          </div>
                          {selectedCase.tags && selectedCase.tags.length > 0 && (
                            <>
                              <p className="intel-label mt-4 mb-2">Tags</p>
                              <div className="flex flex-wrap gap-2">
                                {selectedCase.tags.map((tag) => (
                                  <span key={tag} className="text-[10px] px-2 py-1 bg-elevated text-text-muted font-medium uppercase tracking-wider border border-border">
                                    {tag}
                                  </span>
                                ))}
                              </div>
                            </>
                          )}
                        </div>

                        <div className="intel-card p-4">
                          <p className="intel-label mb-3">Timeline & Notes</p>
                          <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
                            {selectedCase.notes.length > 0 ? selectedCase.notes.map((note) => (
                              <div key={note.id} className="bg-elevated px-4 py-3 border border-border">
                                <div className="flex items-center justify-between mb-1">
                                  <span className="text-xs font-semibold text-text-primary">{note.author_name}</span>
                                  <span className="text-[10px] text-text-muted">
                                    {formatDistanceToNow(new Date(note.created_at), { addSuffix: true })}
                                  </span>
                                </div>
                                <p className="text-sm text-text-secondary">{note.content}</p>
                              </div>
                            )) : (
                              <p className="text-sm text-text-muted">No notes yet.</p>
                            )}
                          </div>
                          <div className="flex gap-2 mt-4">
                            <input
                              value={noteText[selectedCase.id] ?? ""}
                              onChange={(e) => setNoteText((p) => ({ ...p, [selectedCase.id]: e.target.value }))}
                              placeholder="Add investigation note..."
                              className="flex-1 bg-elevated text-text-primary text-sm px-4 py-2.5 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted border border-border"
                            />
                            <button
                              onClick={() => addNote(selectedCase.id)}
                              disabled={submittingNote === selectedCase.id}
                              className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors disabled:opacity-50"
                            >
                              {submittingNote === selectedCase.id ? "..." : "Add Note"}
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function MetricBox({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof Activity;
  label: string;
  value: string | number;
}) {
  return (
    <div className="intel-card p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="intel-label">{label}</p>
        <Icon size={14} className="text-text-muted" />
      </div>
      <p className="text-xl text-text-primary font-semibold mt-3">{value}</p>
    </div>
  );
}

type CaseAnalysisResult = {
  pattern: string;
  confidence: string;
  recommended_action: string;
  action_detail: string;
  sar_draft: string;
  key_indicators?: string[];
  ml_signals?: string[];
  risk_summary: {
    max_fraud_score: number;
    community_hits: number;
    alert_count: number;
  };
  network?: {
    ring_detected?: boolean;
    unique_accounts: number;
  };
};

const ACTION_COLORS: Record<string, string> = {
  BLOCK: "text-fraud bg-fraud/10 border-fraud/30",
  ESCALATE: "text-[#FF5722] bg-[#FF5722]/10 border-[#FF5722]/30",
  REVIEW: "text-warning bg-warning/10 border-warning/30",
  MONITOR: "text-safe bg-safe/10 border-safe/30",
};

const CONFIDENCE_COLORS: Record<string, string> = {
  HIGH: "text-fraud",
  MEDIUM: "text-warning",
  LOW: "text-safe",
};

function CaseAnalysisPanel({ result }: { result: CaseAnalysisResult }) {
  const [showSar, setShowSar] = useState(false);
  const actionColor = ACTION_COLORS[result.recommended_action] ?? "text-text-muted bg-elevated border-border";
  const confColor = CONFIDENCE_COLORS[result.confidence] ?? "text-text-muted";

  return (
    <div className="space-y-4 fade-in">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-widest mb-1">Fraud Pattern</p>
          <p className="text-sm font-semibold text-text-primary">{result.pattern}</p>
        </div>
        <div className="text-right shrink-0">
          <p className="text-[10px] text-text-muted uppercase tracking-widest mb-1">Confidence</p>
          <p className={clsx("text-sm font-bold", confColor)}>{result.confidence}</p>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2">
        {[
          { label: "Peak Fraud Score", value: `${(result.risk_summary.max_fraud_score * 100).toFixed(0)}%` },
          { label: "Community Hits", value: result.risk_summary.community_hits },
          { label: "Alerts Linked", value: result.risk_summary.alert_count },
        ].map(({ label, value }) => (
          <div key={label} className="bg-card px-3 py-2 text-center border border-border">
            <p className="font-display text-lg text-text-primary">{value}</p>
            <p className="text-[10px] text-text-muted uppercase tracking-wider">{label}</p>
          </div>
        ))}
      </div>

      {result.key_indicators?.length ? (
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-widest mb-2">Key Indicators</p>
          <ul className="space-y-1">
            {result.key_indicators.map((ind, i) => (
              <li key={i} className="text-xs text-text-secondary flex gap-2">
                <span className="text-fraud mt-0.5 shrink-0">{">"}</span>
                {ind}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {result.ml_signals?.length ? (
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-widest mb-2">ML Model Signals</p>
          <div className="flex flex-wrap gap-1">
            {result.ml_signals.map((sig, i) => (
              <span key={i} className="text-[10px] px-2 py-0.5 bg-card text-text-muted font-medium border border-border">{sig}</span>
            ))}
          </div>
        </div>
      ) : null}

      {result.network?.ring_detected && (
        <div className="bg-fraud/10 border border-fraud/30 px-3 py-2">
          <p className="text-xs font-semibold text-fraud">Fraud Ring Detected</p>
          <p className="text-[11px] text-text-secondary mt-0.5">
            {result.network.unique_accounts} linked accounts share repeated suspicious patterns.
          </p>
        </div>
      )}

      <div className={clsx("border px-3 py-3", actionColor)}>
        <p className="text-[10px] font-bold uppercase tracking-widest mb-1">
          Recommended Action: {result.recommended_action}
        </p>
        <p className="text-xs leading-relaxed">{result.action_detail}</p>
      </div>

      <div>
        <button
          onClick={() => setShowSar((p) => !p)}
          className="text-[10px] text-text-muted uppercase tracking-widest hover:text-text-primary transition-colors"
        >
          {showSar ? "Hide" : "Show"} SAR Draft {">"}
        </button>
        {showSar && (
          <pre className="mt-2 bg-card text-text-secondary text-[11px] px-3 py-3 leading-relaxed whitespace-pre-wrap font-mono border border-border">
            {result.sar_draft}
          </pre>
        )}
      </div>
    </div>
  );
}
