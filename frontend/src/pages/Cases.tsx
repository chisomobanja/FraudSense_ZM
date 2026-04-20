import { useEffect, useState } from "react";
import { casesApi } from "../services/api";
import { Case, CasePriority, CaseStatus } from "../types";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { Plus, ChevronDown, ChevronUp, AlertCircle, Activity } from "lucide-react";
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
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [newCase, setNewCase] = useState({ title: "", description: "", priority: "medium" });
  const [noteText, setNoteText] = useState<Record<string, string>>({});
  const [submittingNote, setSubmittingNote] = useState<string | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [analysis, setAnalysis] = useState<Record<string, any>>({});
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

  useEffect(() => { fetchCases(); }, [statusFilter]);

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

  return (
    <div className="fade-in">
      <Header title="Case Management" subtitle="Open fraud investigations" />

      {/* Top actions */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex gap-1">
          {["", "open", "investigating", "escalated", "closed_fraud", "closed_cleared"].map((s) => (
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
        <button
          onClick={() => setShowCreate((p) => !p)}
          className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors"
        >
          <Plus size={14} /> New Case
        </button>
      </div>

      {/* Create form */}
      {showCreate && (
        <div className="bg-card p-5 mb-4 fade-in">
          <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-4">New Investigation Case</p>
          <div className="grid grid-cols-2 gap-3 mb-3">
            <input
              value={newCase.title}
              onChange={(e) => setNewCase((p) => ({ ...p, title: e.target.value }))}
              placeholder="Case title *"
              className="col-span-2 bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted"
            />
            <textarea
              value={newCase.description}
              onChange={(e) => setNewCase((p) => ({ ...p, description: e.target.value }))}
              placeholder="Description..."
              rows={2}
              className="col-span-2 bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud resize-none placeholder:text-text-muted"
            />
            <select
              value={newCase.priority}
              onChange={(e) => setNewCase((p) => ({ ...p, priority: e.target.value }))}
              className="bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud"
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
            <button onClick={() => setShowCreate(false)} className="px-4 py-2 bg-elevated text-text-muted text-xs font-semibold hover:text-text-primary">
              Cancel
            </button>
          </div>
        </div>
      )}

      {loading ? (
        <PageLoader />
      ) : (
        <div className="space-y-1">
          {cases.length === 0 && (
            <div className="text-center py-16 text-text-muted">
              <AlertCircle size={32} className="mx-auto mb-3 opacity-30" />
              <p>No cases found</p>
            </div>
          )}
          {cases.map((c) => {
            const expanded = expandedId === c.id;
            const pCfg = PRIORITY_CONFIG[c.priority] ?? PRIORITY_CONFIG.medium;

            return (
              <div key={c.id} className={clsx("bg-card overflow-hidden", expanded && "ring-1 ring-fraud")}>
                <div
                  className="flex items-center gap-4 px-5 py-4 cursor-pointer hover:bg-elevated transition-colors"
                  onClick={() => setExpandedId(expanded ? null : c.id)}
                >
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className={clsx("text-[10px] font-bold tracking-widest px-1.5 py-0.5", pCfg.bg, pCfg.color)}>
                        {pCfg.label}
                      </span>
                      <span className="text-[10px] font-mono text-text-muted">{c.case_number}</span>
                      <span className={clsx("text-[10px] font-semibold uppercase", STATUS_CONFIG[c.status])}>
                        {c.status.replace(/_/g, " ")}
                      </span>
                    </div>
                    <p className="text-sm text-text-primary font-medium truncate">{c.title}</p>
                    {c.tags && c.tags.length > 0 && (
                      <div className="flex gap-1 mt-1">
                        {c.tags.map((tag) => (
                          <span key={tag} className="text-[10px] px-1.5 py-0.5 bg-elevated text-text-muted font-medium">
                            {tag}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-6 shrink-0 text-right">
                    {c.total_amount_at_risk && (
                      <div>
                        <p className="font-display text-sm text-text-primary">
                          {c.total_amount_at_risk.toLocaleString("en-ZM", { maximumFractionDigits: 0 })}
                        </p>
                        <p className="text-[10px] text-text-muted">ZMW at risk</p>
                      </div>
                    )}
                    <div>
                      <p className="font-display text-sm text-text-muted">{c.transaction_count}</p>
                      <p className="text-[10px] text-text-muted">transactions</p>
                    </div>
                    <p className="text-xs text-text-muted">
                      {formatDistanceToNow(new Date(c.created_at), { addSuffix: true })}
                    </p>
                    {expanded ? <ChevronUp size={14} className="text-text-muted" /> : <ChevronDown size={14} className="text-text-muted" />}
                  </div>
                </div>

                {expanded && (
                  <div className="px-6 pb-5 border-t border-border">
                    {c.description && (
                      <p className="text-sm text-text-secondary mt-4 mb-4">{c.description}</p>
                    )}

                    {c.suspect_accounts && c.suspect_accounts.length > 0 && (
                      <div className="mb-4">
                        <p className="text-[10px] text-text-muted uppercase tracking-widest mb-2">Suspect Accounts</p>
                        <div className="flex flex-wrap gap-2">
                          {c.suspect_accounts.map((acc) => (
                            <span key={acc} className="text-xs bg-elevated text-text-secondary px-2 py-1 font-mono">{acc}</span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Status update */}
                    <div className="flex gap-2 mb-5">
                      {(["investigating", "escalated", "closed_fraud", "closed_cleared"] as CaseStatus[]).map((s) => (
                        <button
                          key={s}
                          onClick={() => updateStatus(c.id, s)}
                          disabled={c.status === s}
                          className="px-3 py-1.5 bg-elevated text-text-muted text-[11px] font-semibold uppercase tracking-wider hover:text-text-primary disabled:opacity-30 transition-colors"
                        >
                          {s.replace(/_/g, " ")}
                        </button>
                      ))}
                    </div>

                    {/* Case Analysis */}
                    <div className="mb-5">
                      <button
                        onClick={() => runAnalysis(c.id)}
                        disabled={analysisLoading === c.id}
                        className="flex items-center gap-2 px-4 py-2 bg-elevated text-text-secondary text-xs font-semibold uppercase tracking-wider hover:text-text-primary transition-colors disabled:opacity-50"
                      >
                        <Activity size={13} className={analysisLoading === c.id ? "animate-pulse" : ""} />
                        {analysisLoading === c.id ? "Analysing..." : "Run Fraud Analysis"}
                      </button>

                      {analysisError[c.id] && (
                        <p className="mt-2 text-xs text-fraud">{analysisError[c.id]}</p>
                      )}

                      {analysis[c.id] && (
                        <CaseAnalysisPanel result={analysis[c.id]} />
                      )}
                    </div>

                    {/* Notes */}
                    {c.notes.length > 0 && (
                      <div className="mb-4 space-y-2">
                        {c.notes.map((note) => (
                          <div key={note.id} className="bg-elevated px-4 py-3">
                            <div className="flex items-center justify-between mb-1">
                              <span className="text-xs font-semibold text-text-primary">{note.author_name}</span>
                              <span className="text-[10px] text-text-muted">
                                {formatDistanceToNow(new Date(note.created_at), { addSuffix: true })}
                              </span>
                            </div>
                            <p className="text-sm text-text-secondary">{note.content}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Add note */}
                    <div className="flex gap-2">
                      <input
                        value={noteText[c.id] ?? ""}
                        onChange={(e) => setNoteText((p) => ({ ...p, [c.id]: e.target.value }))}
                        placeholder="Add investigation note..."
                        className="flex-1 bg-elevated text-text-primary text-sm px-4 py-2.5 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted"
                      />
                      <button
                        onClick={() => addNote(c.id)}
                        disabled={submittingNote === c.id}
                        className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#cc0f22] transition-colors disabled:opacity-50"
                      >
                        {submittingNote === c.id ? "..." : "Add Note"}
                      </button>
                    </div>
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

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function CaseAnalysisPanel({ result }: { result: any }) {
  const [showSar, setShowSar] = useState(false);
  const actionColor = ACTION_COLORS[result.recommended_action] ?? "text-text-muted bg-elevated border-border";
  const confColor = CONFIDENCE_COLORS[result.confidence] ?? "text-text-muted";

  return (
    <div className="mt-3 bg-elevated border border-border p-4 space-y-4 fade-in">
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

      {/* Score grid */}
      <div className="grid grid-cols-3 gap-2">
        {[
          { label: "Peak Fraud Score", value: `${(result.risk_summary.max_fraud_score * 100).toFixed(0)}%` },
          { label: "Community Hits", value: result.risk_summary.community_hits },
          { label: "Alerts Linked", value: result.risk_summary.alert_count },
        ].map(({ label, value }) => (
          <div key={label} className="bg-card px-3 py-2 text-center">
            <p className="font-display text-lg text-text-primary">{value}</p>
            <p className="text-[10px] text-text-muted uppercase tracking-wider">{label}</p>
          </div>
        ))}
      </div>

      {/* Key indicators */}
      {result.key_indicators?.length > 0 && (
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-widest mb-2">Key Indicators</p>
          <ul className="space-y-1">
            {result.key_indicators.map((ind: string, i: number) => (
              <li key={i} className="text-xs text-text-secondary flex gap-2">
                <span className="text-fraud mt-0.5 shrink-0">›</span>
                {ind}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* ML signals */}
      {result.ml_signals?.length > 0 && (
        <div>
          <p className="text-[10px] text-text-muted uppercase tracking-widest mb-2">ML Model Signals</p>
          <div className="flex flex-wrap gap-1">
            {result.ml_signals.map((sig: string, i: number) => (
              <span key={i} className="text-[10px] px-2 py-0.5 bg-card text-text-muted font-medium">{sig}</span>
            ))}
          </div>
        </div>
      )}

      {/* Network */}
      {result.network?.ring_detected && (
        <div className="bg-fraud/10 border border-fraud/30 px-3 py-2">
          <p className="text-xs font-semibold text-fraud">Fraud Ring Detected</p>
          <p className="text-[11px] text-text-secondary mt-0.5">
            {result.network.unique_accounts} linked accounts — same accounts appear as both sender and receiver
          </p>
        </div>
      )}

      {/* Recommended action */}
      <div className={clsx("border px-3 py-3", actionColor)}>
        <p className="text-[10px] font-bold uppercase tracking-widest mb-1">
          Recommended Action: {result.recommended_action}
        </p>
        <p className="text-xs leading-relaxed">{result.action_detail}</p>
      </div>

      {/* SAR draft toggle */}
      <div>
        <button
          onClick={() => setShowSar((p) => !p)}
          className="text-[10px] text-text-muted uppercase tracking-widest hover:text-text-primary transition-colors"
        >
          {showSar ? "Hide" : "Show"} SAR Draft ›
        </button>
        {showSar && (
          <pre className="mt-2 bg-card text-text-secondary text-[11px] px-3 py-3 leading-relaxed whitespace-pre-wrap font-mono">
            {result.sar_draft}
          </pre>
        )}
      </div>
    </div>
  );
}
