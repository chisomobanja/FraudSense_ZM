import { useEffect, useMemo, useState } from "react";
import { casesApi } from "../services/api";
import { Case, CasePriority, CaseStatus } from "../types";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { Plus, AlertCircle, Activity, FileText, Sigma, Link2, Clock3 } from "lucide-react";
import clsx from "clsx";

const PRIORITY_CONFIG: Record<CasePriority, { label: string; color: string }> = {
  critical: { label: "CRITICAL", color: "text-fraud" },
  high: { label: "HIGH", color: "text-[#FF5722]" },
  medium: { label: "MEDIUM", color: "text-warning" },
  low: { label: "LOW", color: "text-safe" },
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
        <div className="flex items-center justify-between gap-3 flex-wrap mb-6">
          <div className="flex gap-px bg-border rounded-sm overflow-hidden">
            {["", "open", "investigating", "pending_evidence", "escalated", "closed_fraud", "closed_cleared"].map((s) => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={clsx(
                  "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                  statusFilter === s ? "bg-fraud text-white" : "bg-transparent text-text-muted hover:bg-[#F9FAFB]"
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
          <div className="mb-6 border-b border-border pb-6">
            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-4">New Investigation Case</p>
            <div className="grid md:grid-cols-2 gap-3 mb-3">
              <input
                value={newCase.title}
                onChange={(e) => setNewCase((p) => ({ ...p, title: e.target.value }))}
                placeholder="Case title *"
                className="md:col-span-2 bg-transparent text-text-primary text-sm px-4 py-3 outline-none focus:outline-none placeholder:text-text-muted border-b border-border"
              />
              <textarea
                value={newCase.description}
                onChange={(e) => setNewCase((p) => ({ ...p, description: e.target.value }))}
                placeholder="Description..."
                rows={2}
                className="md:col-span-2 bg-transparent text-text-primary text-sm px-4 py-3 outline-none focus:outline-none resize-none placeholder:text-text-muted border-b border-border"
              />
              <select
                value={newCase.priority}
                onChange={(e) => setNewCase((p) => ({ ...p, priority: e.target.value }))}
                className="bg-transparent text-text-primary text-sm px-4 py-3 outline-none focus:outline-none border-b border-border"
              >
                {["critical", "high", "medium", "low"].map((p) => (
                  <option key={p} value={p}>{p.toUpperCase()}</option>
                ))}
              </select>
            </div>
            <div className="flex gap-2 mt-4">
              <button onClick={createCase} className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors">
                Create Case
              </button>
              <button onClick={() => setShowCreate(false)} className="px-4 py-2 text-text-muted text-xs font-semibold hover:text-text-primary">
                Cancel
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <PageLoader />
        ) : (
          <div className="grid grid-cols-1 xl:grid-cols-[360px_minmax(0,1fr)]">
            <div className="border-r border-border pr-6">
              <div className="flex items-center justify-between border-b border-border pb-3 mb-1">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Case Queue</p>
                  <p className="text-[12px] text-text-secondary mt-1">{cases.length} investigations in view</p>
                </div>
                <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider">priority sort</span>
              </div>
              <div className="max-h-[calc(100vh-300px)] overflow-y-auto">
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
                        "w-full text-left py-4 border-b border-border transition-colors",
                        isSelected ? "bg-[#F9FAFB]" : "hover:bg-[#F9FAFB]"
                      )}
                    >
                      <div className="flex items-center justify-between gap-3 mb-2 px-4">
                        <span className={clsx("text-[10px] font-bold tracking-widest", pCfg.color)}>
                          {pCfg.label}
                        </span>
                        <span className="text-[10px] font-mono text-text-muted">{c.case_number}</span>
                      </div>
                      <p className="text-sm text-text-primary font-medium px-4">{c.title}</p>
                      <div className="flex items-center justify-between gap-3 mt-3 text-[10px] font-mono px-4">
                        <span className={clsx("uppercase", STATUS_CONFIG[c.status])}>{c.status.replace(/_/g, " ")}</span>
                        <span className="text-text-muted">{formatDistanceToNow(new Date(c.updated_at), { addSuffix: true })}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="pl-6">
              {!selectedCase ? (
                <div className="py-10 text-center text-text-muted">
                  Select a case to open the investigation workspace.
                </div>
              ) : (
                <>
                  <div className="flex items-start justify-between border-b border-border pb-4 mb-6">
                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Investigation Workspace</p>
                      <h2 className="text-xl text-text-primary font-semibold mt-2">{selectedCase.title}</h2>
                    </div>
                    <span className={clsx("text-[11px] font-mono uppercase tracking-widest", STATUS_CONFIG[selectedCase.status])}>
                      {selectedCase.status.replace(/_/g, " ")}
                    </span>
                  </div>

                  <div className="space-y-6">
                    <div className="flex">
                      <MetricItem icon={Sigma} label="Transactions" value={selectedCase.transaction_count} />
                      <MetricItem icon={Link2} label="Suspects" value={selectedCase.suspect_accounts?.length ?? 0} />
                      <MetricItem icon={Clock3} label="Opened" value={formatDistanceToNow(new Date(selectedCase.created_at), { addSuffix: true })} />
                      <MetricItem
                        icon={FileText}
                        label="Exposure"
                        value={selectedCase.total_amount_at_risk ? `${selectedCase.total_amount_at_risk.toLocaleString()} ZMW` : "N/A"}
                        last
                      />
                    </div>

                    {selectedCase.description && (
                      <div className="border-b border-border pb-6">
                        <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">Summary</p>
                        <p className="text-sm text-text-secondary leading-relaxed">{selectedCase.description}</p>
                      </div>
                    )}

                    <div className="grid grid-cols-1 xl:grid-cols-[1.25fr_0.75fr] gap-8">
                      <div className="space-y-6">
                        <div>
                          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">Case Controls</p>
                          <div className="flex gap-2 flex-wrap">
                            {(["investigating", "escalated", "closed_fraud", "closed_cleared"] as CaseStatus[]).map((s) => (
                            <button
                              key={s}
                              onClick={() => updateStatus(selectedCase.id, s)}
                              disabled={selectedCase.status === s}
                              className="px-3 py-1.5 text-text-muted text-[11px] font-semibold uppercase tracking-wider hover:bg-[#F9FAFB] disabled:opacity-30 transition-colors"
                            >
                              {s.replace(/_/g, " ")}
                            </button>
                            ))}
                          </div>
                        </div>

                        <div>
                          <div className="flex items-center justify-between gap-3 mb-3">
                            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Analyst Augmentation</p>
                            <button
                              onClick={() => runAnalysis(selectedCase.id)}
                              disabled={analysisLoading === selectedCase.id}
                              className="flex items-center gap-2 px-4 py-2 text-text-secondary text-xs font-semibold uppercase tracking-wider hover:bg-[#F9FAFB] transition-colors disabled:opacity-50"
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

                      <div className="space-y-6">
                        <div>
                          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">Connected Entities</p>
                          <div className="space-y-2">
                            {(selectedCase.suspect_accounts?.length ? selectedCase.suspect_accounts : ["No suspect accounts linked"]).map((acc) => (
                              <div key={acc} className="px-3 py-2 text-xs text-text-secondary font-mono border-b border-border">
                                {acc}
                              </div>
                            ))}
                          </div>
                          {selectedCase.tags && selectedCase.tags.length > 0 && (
                            <>
                              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mt-5 mb-2">Tags</p>
                              <div className="flex flex-wrap gap-2">
                                {selectedCase.tags.map((tag) => (
                                  <span key={tag} className="text-[10px] text-text-muted font-medium uppercase tracking-wider">
                                    {tag}
                                  </span>
                                ))}
                              </div>
                            </>
                          )}
                        </div>

                        <div>
                          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">Timeline & Notes</p>
                          <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
                            {selectedCase.notes.length > 0 ? selectedCase.notes.map((note) => (
                              <div key={note.id} className="border-b border-border pb-3">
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
                              className="flex-1 bg-transparent text-text-primary text-sm px-4 py-2.5 outline-none focus:outline-none placeholder:text-text-muted border-b border-border"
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

function MetricItem({
  icon: Icon,
  label,
  value,
  last,
}: {
  icon: typeof Activity;
  label: string;
  value: string | number;
  last?: boolean;
}) {
  return (
    <div className={clsx("flex-1 px-5 py-3", !last && "border-r border-border")}>
      <div className="flex items-center justify-between gap-2 mb-1">
        <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">{label}</p>
        <Icon size={14} className="text-text-muted" />
      </div>
      <p className="text-xl text-text-primary font-semibold">{value}</p>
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

const CONFIDENCE_COLORS: Record<string, string> = {
  HIGH: "text-fraud",
  MEDIUM: "text-warning",
  LOW: "text-safe",
};

function CaseAnalysisPanel({ result }: { result: CaseAnalysisResult }) {
  const [showSar, setShowSar] = useState(false);
  const confColor = CONFIDENCE_COLORS[result.confidence] ?? "text-text-muted";

  return (
    <div className="space-y-4 fade-in">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">Fraud Pattern</p>
          <p className="text-sm font-semibold text-text-primary">{result.pattern}</p>
        </div>
        <div className="text-right shrink-0">
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">Confidence</p>
          <p className={clsx("text-sm font-bold", confColor)}>{result.confidence}</p>
        </div>
      </div>

      <div className="flex">
        {[
          { label: "Peak Fraud Score", value: `${(result.risk_summary.max_fraud_score * 100).toFixed(0)}%` },
          { label: "Community Hits", value: result.risk_summary.community_hits },
          { label: "Alerts Linked", value: result.risk_summary.alert_count },
        ].map(({ label, value }, idx, arr) => (
          <div key={label} className={clsx("flex-1 px-4 py-3 text-center", idx < arr.length - 1 && "border-r border-border")}>
            <p className="font-display text-lg text-text-primary">{value}</p>
            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">{label}</p>
          </div>
        ))}
      </div>

      {result.key_indicators?.length ? (
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-2">Key Indicators</p>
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
          <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-2">ML Model Signals</p>
          <div className="flex flex-wrap gap-1">
            {result.ml_signals.map((sig, i) => (
              <span key={i} className="text-[10px] text-text-muted font-medium">{sig}</span>
            ))}
          </div>
        </div>
      ) : null}

      {result.network?.ring_detected && (
        <div className="border-l-2 border-fraud pl-3 py-2">
          <p className="text-xs font-semibold text-fraud">Fraud Ring Detected</p>
          <p className="text-[11px] text-text-secondary mt-0.5">
            {result.network.unique_accounts} linked accounts share repeated suspicious patterns.
          </p>
        </div>
      )}

      <div className="text-text-secondary">
        <p className="text-[10px] font-bold uppercase tracking-widest mb-1">
          Recommended Action: {result.recommended_action}
        </p>
        <p className="text-xs leading-relaxed">{result.action_detail}</p>
      </div>

      <div>
        <button
          onClick={() => setShowSar((p) => !p)}
          className="text-[10px] font-bold uppercase tracking-widest text-text-muted hover:text-text-primary transition-colors"
        >
          {showSar ? "Hide" : "Show"} SAR Draft {">"}
        </button>
        {showSar && (
          <pre className="mt-2 text-text-secondary text-[11px] px-3 py-3 leading-relaxed whitespace-pre-wrap font-mono border border-border">
            {result.sar_draft}
          </pre>
        )}
      </div>
    </div>
  );
}
