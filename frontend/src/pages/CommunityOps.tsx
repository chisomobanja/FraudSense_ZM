import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";
import { formatDistanceToNow } from "date-fns";
import clsx from "clsx";
import { CheckCircle2, Clock3, ExternalLink, KeyRound, ShieldAlert, XCircle, FileSearch, MessageSquare } from "lucide-react";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { communityApi } from "../services/api";
import { useAuth } from "../context/AuthContext";
import type { BusinessApiKey, CommunityModerationStats, ScamReport } from "../types";

const BASE = import.meta.env.VITE_API_URL || "";

const STATUS_STYLES = {
  pending: "text-warning",
  verified: "text-safe",
  rejected: "text-fraud",
} as const;

export function CommunityOps() {
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("pending");
  const [reports, setReports] = useState<ScamReport[]>([]);
  const [stats, setStats] = useState<CommunityModerationStats | null>(null);
  const [keys, setKeys] = useState<BusinessApiKey[]>([]);
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const canManageKeys = user?.role === "super_admin" || user?.role === "admin";

  async function loadData(filter = statusFilter) {
    setLoading(true);
    try {
      const [statsRes, reportsRes, keysRes] = await Promise.all([
        communityApi.moderationStats(),
        communityApi.moderationReports({ status: filter, limit: 50 }),
        communityApi.listKeys(),
      ]);
      setStats(statsRes.data);
      setReports(reportsRes.data);
      setKeys(keysRes.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData(statusFilter);
  }, [statusFilter]);

  useEffect(() => {
    if (!reports.length) {
      setSelectedId(null);
      return;
    }
    if (!selectedId || !reports.some((report) => report.id === selectedId)) {
      setSelectedId(reports[0].id);
    }
  }, [reports, selectedId]);

  async function reviewReport(reportId: string, status: "verified" | "rejected") {
    setReviewingId(reportId);
    try {
      await communityApi.reviewReport(reportId, {
        status,
        review_notes: reviewNotes[reportId] || undefined,
      });
      await loadData(statusFilter);
    } finally {
      setReviewingId(null);
    }
  }

  async function toggleKey(key: BusinessApiKey) {
    await communityApi.updateKey(key.id, { is_active: !key.is_active });
    await loadData(statusFilter);
  }

  const selectedReport = useMemo(
    () => reports.find((report) => report.id === selectedId) ?? null,
    [reports, selectedId]
  );

  return (
    <div className="fade-in">
      <Header
        title="Community Ops"
        subtitle="Moderation and business API control"
      />

      {loading ? (
        <PageLoader />
      ) : (
        <div className="px-6 py-6 space-y-6">
          {stats && (
            <div className="flex border border-border">
              <StatCard label="Total Reports" value={stats.total_reports} icon={<ShieldAlert size={14} />} />
              <StatCard label="Pending" value={stats.pending_reports} icon={<Clock3 size={14} />} accent="text-warning" />
              <StatCard label="Verified" value={stats.verified_reports} icon={<CheckCircle2 size={14} />} accent="text-safe" />
              <StatCard label="Rejected" value={stats.rejected_reports} icon={<XCircle size={14} />} accent="text-fraud" />
              <StatCard label="Active Keys" value={stats.active_keys} icon={<KeyRound size={14} />} />
              <StatCard label="API Lookups" value={stats.total_lookups} icon={<ExternalLink size={14} />} />
            </div>
          )}

          <div className="grid grid-cols-1 xl:grid-cols-[360px_minmax(0,1fr)] gap-4">
            <div className="border border-border">
              <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Moderation Queue</p>
                  <p className="text-[12px] text-text-secondary mt-1">Analyst-reviewed public intelligence pipeline</p>
                </div>
                <div className="flex gap-px bg-border rounded-sm overflow-hidden">
                  {["pending", "verified", "rejected"].map((status) => (
                    <button
                      key={status}
                      onClick={() => setStatusFilter(status)}
                      className={clsx(
                        "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                        statusFilter === status ? "bg-fraud text-white" : "bg-white text-text-muted hover:text-text-primary"
                      )}
                    >
                      {status}
                    </button>
                  ))}
                </div>
              </div>

              <div className="max-h-[calc(100vh-250px)] overflow-y-auto">
                {reports.length === 0 && (
                  <div className="px-5 py-10 text-center text-text-muted text-sm">
                    No reports found for this filter.
                  </div>
                )}

                {reports.map((report) => (
                  <button
                    key={report.id}
                    onClick={() => setSelectedId(report.id)}
                    className={clsx(
                      "w-full text-left px-5 py-4 border-b border-border transition-colors",
                      selectedId === report.id ? "bg-[#F9FAFB]" : "hover:bg-[#F9FAFB]"
                    )}
                  >
                    <div className="flex items-center justify-between gap-3 mb-2">
                      <p className="font-mono text-sm text-text-primary">{report.phone_number}</p>
                      <span className={clsx("text-[11px] font-bold uppercase tracking-widest", STATUS_STYLES[report.status])}>
                        {report.status}
                      </span>
                    </div>
                    <p className="text-[11px] text-text-muted uppercase tracking-wider">{report.category.replace(/_/g, " ")}</p>
                    <p className="text-sm text-text-secondary leading-relaxed mt-2">{report.description}</p>
                    <p className="text-[10px] font-mono text-text-muted mt-3">
                      {formatDistanceToNow(new Date(report.created_at), { addSuffix: true })}
                    </p>
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-4">
              <div className="border border-border">
                {!selectedReport ? (
                  <div className="p-10 text-center text-text-muted">
                    Select a report to open the review panel.
                  </div>
                ) : (
                  <>
                    <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                      <div>
                        <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Review Detail Panel</p>
                        <h2 className="text-xl text-text-primary font-semibold mt-2">{selectedReport.phone_number}</h2>
                        <p className="text-[12px] text-text-muted uppercase tracking-wider mt-1">
                          {selectedReport.category.replace(/_/g, " ")}
                        </p>
                      </div>
                      <span className={clsx("text-[11px] font-mono uppercase tracking-widest", STATUS_STYLES[selectedReport.status])}>
                        {selectedReport.status}
                      </span>
                    </div>

                    <div className="p-5 space-y-5">
                      <div className="flex border border-border">
                        <PanelMetric icon={FileSearch} label="Evidence Links" value={selectedReport.evidence_urls?.length ?? 0} />
                        <PanelMetric icon={MessageSquare} label="Community Votes" value={selectedReport.upvotes} />
                        <PanelMetric icon={Clock3} label="Age" value={formatDistanceToNow(new Date(selectedReport.created_at), { addSuffix: true })} />
                        <PanelMetric icon={ShieldAlert} label="Reviewer Notes" value={selectedReport.review_notes ? "Present" : "Pending"} />
                      </div>

                      <div className="grid grid-cols-1 xl:grid-cols-[1.1fr_0.9fr] gap-4">
                        <div className="space-y-4">
                          <div className="border border-border">
                            <div className="px-5 py-4 border-b border-border">
                              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Narrative</p>
                            </div>
                            <div className="p-5">
                              <p className="text-sm text-text-secondary leading-relaxed">{selectedReport.description}</p>
                            </div>
                          </div>

                          {selectedReport.message_text && (
                            <div className="border border-border">
                              <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Verbatim Scam Message</p>
                                <p className="text-[10px] text-text-muted">Only verified reports export to the training dataset</p>
                              </div>
                              <div className="p-5">
                                <p className="text-sm text-text-primary font-mono leading-relaxed whitespace-pre-wrap">{selectedReport.message_text}</p>
                              </div>
                            </div>
                          )}

                          <div className="border border-border">
                            <div className="px-5 py-4 border-b border-border">
                              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Reviewer Notes</p>
                            </div>
                            <div className="p-5">
                              <textarea
                                value={reviewNotes[selectedReport.id] ?? selectedReport.review_notes ?? ""}
                                onChange={(e) => setReviewNotes((prev) => ({ ...prev, [selectedReport.id]: e.target.value }))}
                                rows={5}
                                placeholder="Add internal review notes"
                                className="w-full bg-white border border-border px-3 py-2 text-sm text-text-primary outline-none focus:border-[#1A1A1A] resize-none"
                              />
                              <div className="flex gap-2 mt-4">
                                <button
                                  onClick={() => reviewReport(selectedReport.id, "verified")}
                                  disabled={reviewingId === selectedReport.id}
                                  className="px-4 py-2 text-xs font-semibold bg-safe text-black hover:opacity-90 disabled:opacity-50"
                                >
                                  Verify
                                </button>
                                <button
                                  onClick={() => reviewReport(selectedReport.id, "rejected")}
                                  disabled={reviewingId === selectedReport.id}
                                  className="px-4 py-2 text-xs font-semibold bg-fraud text-white hover:opacity-90 disabled:opacity-50"
                                >
                                  Reject
                                </button>
                              </div>
                            </div>
                          </div>
                        </div>

                        <div className="space-y-4">
                          <div className="border border-border">
                            <div className="px-5 py-4 border-b border-border">
                              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Evidence Preview</p>
                            </div>
                            <div className="p-5">
                              {selectedReport.evidence_description && (
                                <p className="text-sm text-text-secondary mb-3">
                                  {selectedReport.evidence_description}
                                </p>
                              )}
                              {!!selectedReport.evidence_urls?.length ? (
                                <div className="space-y-2">
                                  {selectedReport.evidence_urls.map((url) => (
                                    <a
                                      key={url}
                                      href={`${BASE}${url}`}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="flex items-center justify-between gap-3 px-3 py-2 text-xs text-info hover:text-text-primary border border-border"
                                    >
                                      <span className="truncate">View uploaded evidence</span>
                                      <ExternalLink size={12} />
                                    </a>
                                  ))}
                                </div>
                              ) : (
                                <p className="text-sm text-text-muted">No evidence files attached.</p>
                              )}
                            </div>
                          </div>

                          <div className="border border-border">
                            <div className="px-5 py-4 border-b border-border">
                              <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Submission Metadata</p>
                            </div>
                            <div className="p-5">
                              <div className="text-sm">
                                <div className="flex items-center justify-between gap-3 border-b border-border px-3 py-2">
                                  <span className="text-text-muted">Reporter Email</span>
                                  <span className="text-text-primary">{selectedReport.reporter_email ?? "Not provided"}</span>
                                </div>
                                <div className="flex items-center justify-between gap-3 border-b border-border px-3 py-2">
                                  <span className="text-text-muted">Created</span>
                                  <span className="text-text-primary">{new Date(selectedReport.created_at).toLocaleString()}</span>
                                </div>
                                <div className="flex items-center justify-between gap-3 px-3 py-2">
                                  <span className="text-text-muted">Votes</span>
                                  <span className="text-text-primary">{selectedReport.upvotes}</span>
                                </div>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </>
                )}
              </div>

              <div className="border border-border">
                <div className="px-5 py-4 border-b border-border">
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Business API Keys</p>
                    <p className="text-[12px] text-text-secondary mt-1">Monitor customer access and usage ceilings.</p>
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b border-border">
                        {["Customer", "Plan", "Usage Today", "Total Lookups", "Last Used", "Status", "Action"].map((label) => (
                          <th key={label} className="text-left px-5 py-3 text-[10px] font-semibold uppercase tracking-widest text-text-muted">
                            {label}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {keys.map((key) => (
                        <tr key={key.id} className="border-b border-border hover:bg-[#F9FAFB] transition-colors">
                          <td className="px-5 py-3">
                            <p className="text-sm font-semibold text-text-primary">{key.name}</p>
                            <p className="text-xs text-text-muted">{key.email}</p>
                            <p className="text-[11px] text-text-muted font-mono mt-1">{key.key_prefix}...</p>
                          </td>
                          <td className="px-5 py-3 text-xs text-text-primary uppercase">{key.tier}</td>
                          <td className="px-5 py-3 text-xs text-text-muted">
                            {key.usage_today.toLocaleString()} / {key.daily_limit.toLocaleString()}
                          </td>
                          <td className="px-5 py-3 text-xs text-text-muted">{key.total_lookups.toLocaleString()}</td>
                          <td className="px-5 py-3 text-xs text-text-muted">
                            {key.last_used_at ? formatDistanceToNow(new Date(key.last_used_at), { addSuffix: true }) : "Never"}
                          </td>
                          <td className="px-5 py-3">
                            <span className={clsx("text-xs font-semibold uppercase", key.is_active ? "text-safe" : "text-fraud")}>
                              {key.is_active ? "Active" : "Disabled"}
                            </span>
                          </td>
                          <td className="px-5 py-3">
                            <button
                              onClick={() => toggleKey(key)}
                              disabled={!canManageKeys}
                              className="text-xs font-medium text-text-muted hover:text-text-primary"
                            >
                              {canManageKeys ? (key.is_active ? "Disable" : "Enable") : "Admin only"}
                            </button>
                          </td>
                        </tr>
                      ))}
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

function StatCard({
  label,
  value,
  icon,
  accent,
}: {
  label: string;
  value: number;
  icon: ReactNode;
  accent?: string;
}) {
  return (
    <div className="flex-1 px-5 py-4 border-r border-border last:border-r-0">
      <div className={clsx("flex items-center gap-2 text-text-muted text-xs uppercase tracking-widest", accent)}>
        {icon}
        {label}
      </div>
      <p className="font-display text-2xl text-text-primary mt-2">{value.toLocaleString()}</p>
    </div>
  );
}

function PanelMetric({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof ShieldAlert;
  label: string;
  value: string | number;
}) {
  return (
    <div className="flex-1 px-5 py-4 border-r border-border last:border-r-0">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10px] font-bold uppercase tracking-widest text-text-muted">{label}</span>
        <Icon size={14} className="text-text-muted" />
      </div>
      <p className="font-display text-xl text-text-primary mt-2">{value}</p>
    </div>
  );
}
