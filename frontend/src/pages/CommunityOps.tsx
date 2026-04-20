import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { formatDistanceToNow } from "date-fns";
import clsx from "clsx";
import { CheckCircle2, Clock3, ExternalLink, KeyRound, ShieldAlert, XCircle } from "lucide-react";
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

  return (
    <div className="fade-in">
      <Header
        title="Community Operations"
        subtitle="Review public scam reports, publish verified intelligence, and manage business API access"
      />

      {loading ? (
        <PageLoader />
      ) : (
        <div className="space-y-6">
          {stats && (
            <div className="grid grid-cols-2 xl:grid-cols-6 gap-3">
              <StatCard label="Total Reports" value={stats.total_reports} icon={<ShieldAlert size={14} />} />
              <StatCard label="Pending" value={stats.pending_reports} icon={<Clock3 size={14} />} accent="text-warning" />
              <StatCard label="Verified" value={stats.verified_reports} icon={<CheckCircle2 size={14} />} accent="text-safe" />
              <StatCard label="Rejected" value={stats.rejected_reports} icon={<XCircle size={14} />} accent="text-fraud" />
              <StatCard label="Active Keys" value={stats.active_keys} icon={<KeyRound size={14} />} />
              <StatCard label="API Lookups" value={stats.total_lookups} icon={<ExternalLink size={14} />} />
            </div>
          )}

          <div className="bg-card overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-border">
              <div>
                <p className="text-sm font-semibold text-text-primary">Moderation Queue</p>
                <p className="text-xs text-text-muted mt-1">Only verified reports are visible to the public community database.</p>
              </div>
              <div className="flex gap-2">
                {["pending", "verified", "rejected"].map((status) => (
                  <button
                    key={status}
                    onClick={() => setStatusFilter(status)}
                    className={clsx(
                      "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                      statusFilter === status ? "bg-fraud text-white" : "bg-elevated text-text-muted hover:text-text-primary"
                    )}
                  >
                    {status}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1 p-1">
              {reports.length === 0 && (
                <div className="px-5 py-10 text-center text-text-muted text-sm">
                  No reports found for this filter.
                </div>
              )}

              {reports.map((report) => (
                <div key={report.id} className="bg-surface px-5 py-4">
                  <div className="flex items-start justify-between gap-6">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-3 mb-2">
                        <p className="font-mono text-sm text-text-primary">{report.phone_number}</p>
                        <span className={clsx("text-[11px] font-bold uppercase tracking-widest", STATUS_STYLES[report.status])}>
                          {report.status}
                        </span>
                        <span className="text-[11px] text-text-muted uppercase tracking-wider">{report.category.replace(/_/g, " ")}</span>
                      </div>
                      <p className="text-sm text-text-secondary leading-relaxed">{report.description}</p>
                      <div className="flex flex-wrap gap-4 mt-3 text-xs text-text-muted">
                        <span>{formatDistanceToNow(new Date(report.created_at), { addSuffix: true })}</span>
                        <span>{report.reporter_email ?? "No reporter email"}</span>
                        <span>{report.upvotes} community votes</span>
                      </div>
                      {report.evidence_description && (
                        <p className="mt-3 text-xs text-text-muted">
                          Evidence note: <span className="text-text-secondary">{report.evidence_description}</span>
                        </p>
                      )}
                      {!!report.evidence_urls?.length && (
                        <div className="flex flex-wrap gap-3 mt-2">
                          {report.evidence_urls.map((url) => (
                            <a
                              key={url}
                              href={`${BASE}${url}`}
                              target="_blank"
                              rel="noreferrer"
                              className="text-xs text-info hover:text-text-primary flex items-center gap-1"
                            >
                              <ExternalLink size={11} />
                              View evidence
                            </a>
                          ))}
                        </div>
                      )}
                      <textarea
                        value={reviewNotes[report.id] ?? report.review_notes ?? ""}
                        onChange={(e) => setReviewNotes((prev) => ({ ...prev, [report.id]: e.target.value }))}
                        rows={2}
                        placeholder="Add internal review notes"
                        className="w-full mt-3 bg-elevated border border-border px-3 py-2 text-sm text-text-primary outline-none focus:border-fraud resize-none"
                      />
                    </div>

                    <div className="shrink-0 flex flex-col gap-2 w-32">
                      <button
                        onClick={() => reviewReport(report.id, "verified")}
                        disabled={reviewingId === report.id}
                        className="px-3 py-2 text-xs font-semibold bg-safe text-black hover:opacity-90 disabled:opacity-50"
                      >
                        Verify
                      </button>
                      <button
                        onClick={() => reviewReport(report.id, "rejected")}
                        disabled={reviewingId === report.id}
                        className="px-3 py-2 text-xs font-semibold bg-fraud text-white hover:opacity-90 disabled:opacity-50"
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-card overflow-hidden">
            <div className="px-5 py-4 border-b border-border">
              <p className="text-sm font-semibold text-text-primary">Business API Keys</p>
              <p className="text-xs text-text-muted mt-1">Monitor usage and disable keys that should no longer have access.</p>
            </div>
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
                  <tr key={key.id} className="border-b border-border-subtle hover:bg-elevated transition-colors">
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
    <div className="bg-card p-4">
      <div className={clsx("flex items-center gap-2 text-text-muted text-xs uppercase tracking-widest", accent)}>
        {icon}
        {label}
      </div>
      <p className="font-display text-2xl text-text-primary mt-3">{value.toLocaleString()}</p>
    </div>
  );
}
